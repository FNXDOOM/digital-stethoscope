"use client";
import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { DataSourceMode } from "@/types";

interface DataSourceState {
  mode: DataSourceMode;
  setMode: (mode: DataSourceMode) => void;
  connected: boolean;
  setConnected: (v: boolean) => void;
}

export const useDataSourceStore = create<DataSourceState>()(
  persist(
    (set) => ({
      mode: "live",
      setMode: (mode) => set({ mode }),
      connected: false,
      setConnected: (connected) => set({ connected }),
    }),
    {
      name: "ds2-data-source-v2",
    }
  )
);
