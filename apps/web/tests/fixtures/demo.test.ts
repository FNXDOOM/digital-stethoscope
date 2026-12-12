import { describe, it, expect } from "vitest";
import { DEMO_DATASETS, DEMO_DEVICES, DEMO_INCIDENTS, DEMO_SERVICES } from "@/fixtures/demo";

describe("DEMO_DATASETS", () => {
  it("contains all four dataset entries", () => {
    const ids = DEMO_DATASETS.map((d) => d.dataset_id);
    expect(ids).toContain("dongguan");
    expect(ids).toContain("hong_kong");
    expect(ids).toContain("experimental_testbed");
    expect(ids).toContain("ds_piezobench");
  });
  it("marks all datasets as pending audit", () => {
    DEMO_DATASETS.forEach((d) => expect(d.audit_status).toBe("pending"));
  });
  it("record counts are zero before pipeline runs", () => {
    DEMO_DATASETS.forEach((d) => expect(d.record_count).toBe(0));
  });
});

describe("DEMO_DEVICES", () => {
  it("has at least one online device", () => {
    expect(DEMO_DEVICES.some((d) => d.status === "online")).toBe(true);
  });
  it("every device has an id and name", () => {
    DEMO_DEVICES.forEach((d) => {
      expect(d.id).toBeTruthy();
      expect(d.name).toBeTruthy();
    });
  });
});

describe("DEMO_INCIDENTS", () => {
  it("every incident has a detected_at timestamp", () => {
    DEMO_INCIDENTS.forEach((i) => expect(i.detected_at).toBeTruthy());
  });
  it("no incident is marked confirmed_leak in demo fixtures", () => {
    // Demo fixtures should not fabricate confirmed leaks
    const confirmed = DEMO_INCIDENTS.filter((i) => i.confirmed_leak);
    expect(confirmed.length).toBe(0);
  });
});

describe("DEMO_SERVICES", () => {
  it("API Server is healthy", () => {
    const api = DEMO_SERVICES.find((s) => s.name === "API Server");
    expect(api?.status).toBe("healthy");
  });
  it("MQTT Broker is unknown in demo mode", () => {
    const mqtt = DEMO_SERVICES.find((s) => s.name === "MQTT Broker");
    expect(mqtt?.status).toBe("unknown");
  });
});
