# Signal Lab

Digital Stethoscope is a field dashboard for operators and researchers. The
interface should feel precise, grounded, and calm. Its focal point is a forest
green instrument panel for the latest recorded signal, with time labels and
measured data. When the signal is missing, leave the grid empty and say why.

- **Type:** Outfit SemiBold for headings and branding; Work Sans for navigation,
  controls and prose; JetBrains Mono for units, IDs, and readouts.
- **Surfaces:** Ivory canvas and paper panels in light mode; a deep evergreen
  canvas and lighter green-gray panels in dark mode. Use borders for separation.
- **Color:** Forest or mint for primary actions and traces, amber for the
  frequency trace, and distinct text labels for operational severity. Shared
  colors and surface roles live in `apps/web/app/globals.css`.
- **Layout:** Show signal and acquisition state first, then operational totals,
  readings, and alerts. Keep the compact navigation and mobile icon rail
  independent of the work area.
- **Motion:** A short entrance for the two signal workspaces; reduced-motion
  preferences retain all content and feedback.
