import type { ChartBarData, ChartCountInterface } from "@/src/lib/types";

/** Select the ten most recent valid years present in the dataset. */
export function recentYears(rows: ChartCountInterface[]): ChartBarData[] {
  return rows
    .map((item) => ({ name: String(item.label).trim(), count: item.count }))
    .filter((item) => /^\d{4}$/.test(item.name))
    .sort((a, b) => Number(a.name) - Number(b.name))
    .slice(-10);
}
