"""
Centralized feature registry for Digital Stethoscope 2.0.

Every feature has:
  - Unique name
  - Family
  - Mathematical definition (plain text + LaTeX)
  - Input requirements
  - Measurement unit
  - Output dimension
  - Parameter dependencies
  - Applicable sensor modalities
  - Numerical conventions
  - Implementation version

The feature count is DERIVED from this registry — it is never hardcoded.
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Optional
import json, csv
from pathlib import Path


@dataclass
class FeatureEntry:
    name: str
    family: str
    description: str
    definition_text: str
    definition_latex: str
    input_requirements: str
    unit: str
    output_dim: int = 1
    parameters: dict = field(default_factory=dict)
    applicable_modalities: list[str] = field(default_factory=list)
    numerical_notes: str = ""
    invalid_value_handling: str = "Returns NaN on zero denominator"
    version: str = "1.0.0"


# ---------------------------------------------------------------------------
# Time-domain features
# ---------------------------------------------------------------------------
_TD = [
    FeatureEntry("td_mean","time_domain","Signal mean","mu = (1/N) sum x[n]",
        r"\mu = \frac{1}{N}\sum_{n=0}^{N-1} x[n]","N>=1","signal_units"),
    FeatureEntry("td_median","time_domain","Signal median","median of x","\\mathrm{median}(x)","N>=1","signal_units"),
    FeatureEntry("td_std","time_domain","Standard deviation","sigma = sqrt((1/N) sum (x-mu)^2)",
        r"\sigma = \sqrt{\frac{1}{N}\sum(x[n]-\mu)^2}","N>=2","signal_units"),
    FeatureEntry("td_variance","time_domain","Variance","sigma^2",r"\sigma^2","N>=2","signal_units^2"),
    FeatureEntry("td_rms","time_domain","Root mean square","RMS = sqrt((1/N) sum x^2)",
        r"\mathrm{RMS} = \sqrt{\frac{1}{N}\sum x[n]^2}","N>=1","signal_units"),
    FeatureEntry("td_mav","time_domain","Mean absolute value","MAV = (1/N) sum |x|",
        r"\mathrm{MAV} = \frac{1}{N}\sum |x[n]|","N>=1","signal_units"),
    FeatureEntry("td_max","time_domain","Maximum value","max(x)",r"\max(x)","N>=1","signal_units"),
    FeatureEntry("td_min","time_domain","Minimum value","min(x)",r"\min(x)","N>=1","signal_units"),
    FeatureEntry("td_abs_peak","time_domain","Absolute peak","max(|x|)",r"\max|x[n]|","N>=1","signal_units"),
    FeatureEntry("td_peak_to_peak","time_domain","Peak-to-peak amplitude","max(x)-min(x)",
        r"\max(x)-\min(x)","N>=1","signal_units"),
    FeatureEntry("td_iqr","time_domain","Interquartile range","Q3-Q1",r"Q_3 - Q_1","N>=4","signal_units"),
    FeatureEntry("td_skewness","time_domain","Skewness (bias-corrected)","third standardised moment",
        r"\frac{N}{(N-1)(N-2)}\sum\left(\frac{x[n]-\mu}{\sigma}\right)^3","N>=3","dimensionless",
        numerical_notes="SciPy bias=False"),
    FeatureEntry("td_excess_kurtosis","time_domain","Excess kurtosis (Fisher, bias-corrected)",
        "fourth standardised moment minus 3",
        r"\frac{N(N+1)}{(N-1)(N-2)(N-3)}\sum\left(\frac{x-\mu}{\sigma}\right)^4 - \frac{3(N-1)^2}{(N-2)(N-3)}",
        "N>=4","dimensionless",numerical_notes="Fisher definition; 0 for Gaussian"),
    FeatureEntry("td_crest_factor","time_domain","Crest factor","peak/RMS",
        r"\mathrm{CF}=\frac{\max|x|}{\mathrm{RMS}}","RMS>0","dimensionless"),
    FeatureEntry("td_shape_factor","time_domain","Shape factor","RMS/MAV",
        r"\mathrm{SF}=\frac{\mathrm{RMS}}{\mathrm{MAV}}","MAV>0","dimensionless"),
    FeatureEntry("td_impulse_factor","time_domain","Impulse factor","peak/MAV",
        r"\mathrm{IF}=\frac{\max|x|}{\mathrm{MAV}}","MAV>0","dimensionless"),
    FeatureEntry("td_clearance_factor","time_domain","Clearance factor","peak/(mean(sqrt|x|))^2",
        r"\mathrm{CLF}=\frac{\max|x|}{\left(\frac{1}{N}\sum\sqrt{|x[n]|}\right)^2}","N>=1","dimensionless"),
    FeatureEntry("td_zero_crossing_rate","time_domain","Zero-crossing rate",
        "ZCR=(1/(N-1)) sum 1[x[n]*x[n-1]<0]",
        r"\mathrm{ZCR}=\frac{1}{N-1}\sum_{n=1}^{N-1}\mathbf{1}[x[n]x[n-1]<0]","N>=2","1/sample"),
    FeatureEntry("td_signal_energy","time_domain","Signal energy","E=sum x^2",
        r"E=\sum_{n=0}^{N-1}x[n]^2","N>=1","signal_units^2"),
    FeatureEntry("td_mean_square_value","time_domain","Mean square value","MSV=(1/N) sum x^2",
        r"\mathrm{MSV}=\frac{1}{N}\sum x[n]^2","N>=1","signal_units^2"),
]

# ---------------------------------------------------------------------------
# Frequency-domain features
# ---------------------------------------------------------------------------
_FD = [
    FeatureEntry("fd_dominant_freq_hz","frequency_domain","Dominant frequency","argmax |X(f)|",
        r"f^* = \arg\max_f |X(f)|","N>=2","Hz"),
    FeatureEntry("fd_spectral_centroid_hz","frequency_domain","Spectral centroid",
        "f_c = sum(f*|X|)/sum(|X|)",r"f_c=\frac{\sum f|X(f)|}{\sum|X(f)|}","N>=2","Hz"),
    FeatureEntry("fd_spectral_bandwidth_hz","frequency_domain","Spectral bandwidth",
        "BW=sqrt(sum((f-fc)^2*|X|)/sum(|X|))",
        r"\mathrm{BW}=\sqrt{\frac{\sum(f-f_c)^2|X(f)|}{\sum|X(f)|}}","N>=2","Hz"),
    FeatureEntry("fd_spectral_rolloff_hz","frequency_domain","Spectral rolloff (85%)",
        "min f: cum_power(f) >= 0.85 * total_power",
        r"f_{r}:\;\sum_{f'\leq f_r}|X|^2 \geq 0.85\sum|X|^2","N>=2","Hz",
        parameters={"threshold":0.85}),
    FeatureEntry("fd_spectral_flatness","frequency_domain","Spectral flatness (Wiener entropy)",
        "geomean(|X|^2)/arithmean(|X|^2)",
        r"\frac{\exp\!\left(\frac{1}{N}\sum\ln|X|^2\right)}{\frac{1}{N}\sum|X|^2}","N>=2","dimensionless"),
    FeatureEntry("fd_spectral_entropy","frequency_domain","Normalised spectral entropy",
        "H = -sum p(f)*log2(p(f)) / log2(N)",
        r"H=-\frac{\sum p(f)\log_2 p(f)}{\log_2 N}","N>=2","dimensionless"),
    FeatureEntry("fd_spectral_spread_hz","frequency_domain","Spectral spread (= bandwidth)","same as bandwidth",
        r"\text{same as spectral bandwidth}","N>=2","Hz"),
    FeatureEntry("fd_spectral_skewness","frequency_domain","Spectral skewness","third standardised spectral moment",
        r"\frac{\sum(f-f_c)^3|X|}{\mathrm{BW}^3\sum|X|}","N>=2","dimensionless"),
    FeatureEntry("fd_spectral_kurtosis","frequency_domain","Spectral kurtosis (excess)","fourth standardised spectral moment - 3",
        r"\frac{\sum(f-f_c)^4|X|}{\mathrm{BW}^4\sum|X|}-3","N>=2","dimensionless"),
    FeatureEntry("fd_spectral_peak_count","frequency_domain","Spectral peak count",
        "Number of local maxima above 10% of max(|X|)","\\mathrm{count\\ local\\ maxima}","N>=3",
        "count",parameters={"threshold_fraction":0.1}),
]

# ---------------------------------------------------------------------------
# PSD features
# ---------------------------------------------------------------------------
_PSD = [
    FeatureEntry("psd_total_power","psd","Total spectral power (Welch)","integral PSD df",
        r"P=\int_0^{f_s/2} S(f)\,\mathrm{d}f","N>=nperseg","signal_units^2"),
    FeatureEntry("psd_peak_freq_hz","psd","PSD peak frequency","argmax S(f)",r"f_p=\arg\max S(f)","N>=nperseg","Hz"),
    FeatureEntry("psd_peak_value","psd","PSD peak value","max S(f)",r"\max S(f)","N>=nperseg","signal_units^2/Hz"),
    FeatureEntry("psd_mean_value","psd","Mean PSD value","mean S(f)",r"\overline{S}","N>=nperseg","signal_units^2/Hz"),
]

# ---------------------------------------------------------------------------
# Band energy features (4 bands × 2 = 8, generated dynamically)
# ---------------------------------------------------------------------------
_BAND_NAMES = ["band_0_25pct","band_25_50pct","band_50_75pct","band_75_100pct"]
_BE = []
for _bn in _BAND_NAMES:
    _BE.append(FeatureEntry(f"be_{_bn}_abs","band_energy",f"Absolute band energy {_bn}",
        "integral PSD df over band",r"\int_{\text{band}} S(f)\,\mathrm{d}f","N>=nperseg","signal_units^2"))
    _BE.append(FeatureEntry(f"be_{_bn}_rel","band_energy",f"Relative band energy {_bn}",
        "band_abs / total_power",r"\frac{\int_\text{band} S\,\mathrm{d}f}{\int_0^{f_N} S\,\mathrm{d}f}",
        "N>=nperseg","dimensionless"))

# ---------------------------------------------------------------------------
# Wavelet features (level 5, db4 → 6 coefficient groups × 4 features + entropy + level = 26)
# ---------------------------------------------------------------------------
_WT_NAMES = ["cA","cD5","cD4","cD3","cD2","cD1"]
_WT = []
for _wn in _WT_NAMES:
    for _sfx, _desc, _latex in [
        ("energy", "coefficient energy", r"\sum c^2"),
        ("rms",    "coefficient RMS",    r"\sqrt{\frac{1}{N}\sum c^2}"),
        ("std",    "coefficient std",    r"\sigma(c)"),
        ("rel_energy","relative energy", r"E_j/\sum E_j"),
    ]:
        _WT.append(FeatureEntry(f"wt_{_wn}_{_sfx}","wavelet",f"Wavelet {_wn} {_desc}",
            _desc,_latex,"N>=2^level","dimensionless"))
_WT.append(FeatureEntry("wt_entropy","wavelet","Wavelet entropy","-sum p_j*log2(p_j)",
    r"-\sum p_j\log_2 p_j","N>=2^level","dimensionless"))
_WT.append(FeatureEntry("wt_level","wavelet","DWT decomposition level used","actual level applied",
    r"\ell","N>=1","count"))

# ---------------------------------------------------------------------------
# Autocorrelation features
# ---------------------------------------------------------------------------
_LAG_KEYS = ["acf_lag_0001ms","acf_lag_0005ms","acf_lag_0010ms","acf_lag_0050ms","acf_lag_0100ms"]
_AC = [
    FeatureEntry("acf_lag0","autocorrelation","ACF at lag 0 (always 1.0)","R[0]/R[0]=1",r"R[0]=1","N>=1","dimensionless"),
]
for _lk in _LAG_KEYS:
    _AC.append(FeatureEntry(_lk,"autocorrelation",f"Normalised ACF at lag {_lk[8:]}",
        "R[k]/R[0]",r"R[k]/R[0]","N>lag","dimensionless"))
_AC += [
    FeatureEntry("acf_first_peak_lag_samples","autocorrelation","First ACF peak lag (samples)",
        "argmax R[k] for k>0","\\mathrm{argmax}_{k>0} R[k]","N>=4","samples"),
    FeatureEntry("acf_first_peak_lag_seconds","autocorrelation","First ACF peak lag (seconds)",
        "peak_lag / fs","k_*/f_s","N>=4","seconds"),
    FeatureEntry("acf_first_peak_value","autocorrelation","First ACF peak value",
        "R[k*]/R[0]","R[k^*]","N>=4","dimensionless"),
    FeatureEntry("acf_decay_rate","autocorrelation","ACF exponential decay rate",
        "negative slope of log|R[k]| vs lag","\\alpha","N>=4","1/second"),
]

# ---------------------------------------------------------------------------
# Full registry
# ---------------------------------------------------------------------------
ALL_FEATURES: list[FeatureEntry] = _TD + _FD + _PSD + _BE + _WT + _AC

# Verify uniqueness
_names = [f.name for f in ALL_FEATURES]
assert len(_names) == len(set(_names)), "Duplicate feature names in registry!"

FEATURE_COUNT = len(ALL_FEATURES)
FEATURE_NAMES = [f.name for f in ALL_FEATURES]
FEATURE_FAMILIES = sorted({f.family for f in ALL_FEATURES})


def get_feature(name: str) -> FeatureEntry:
    for f in ALL_FEATURES:
        if f.name == name:
            return f
    raise KeyError(f"Feature '{name}' not in registry.")


def save_manifest(out_dir: str | Path) -> dict:
    """Save feature_manifest.json, .csv, and feature_count_report.json."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    records = [asdict(f) for f in ALL_FEATURES]

    # JSON
    manifest_path = out_dir / "feature_manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump({"feature_count": FEATURE_COUNT, "features": records}, fh, indent=2)

    # CSV
    csv_path = out_dir / "feature_manifest.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)

    # Count report
    family_counts = {}
    for f in ALL_FEATURES:
        family_counts[f.family] = family_counts.get(f.family, 0) + 1
    count_report = {
        "total_feature_count": FEATURE_COUNT,
        "by_family": family_counts,
        "feature_names": FEATURE_NAMES,
    }
    report_path = out_dir / "feature_count_report.json"
    with open(report_path, "w", encoding="utf-8") as fh:
        json.dump(count_report, fh, indent=2)

    return count_report
