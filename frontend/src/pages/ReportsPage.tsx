import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { getDashboardSummary, getDowntimeReport } from '../api/reports';

const DAY_OPTIONS = [7, 30, 90];

function fmtMinutes(value: number) {
  if (value < 60) return `${value} min`;
  const hours = (value / 60).toFixed(1);
  return `${hours} hr`;
}


export default function ReportsPage() {
  const [days, setDays] = useState(30);

  const { data: summary, isLoading: summaryLoading } = useQuery({
    queryKey: ['dashboard-summary'],
    queryFn: getDashboardSummary,
  });

  const { data: downtime, isLoading: downtimeLoading } = useQuery({
    queryKey: ['downtime-report', days],
    queryFn: () => getDowntimeReport(days),
  });

  const cards = summary ? [
    { label: 'Assets', value: summary.asset_count, tone: 'bg-slate-900 text-white' },
    { label: 'Documents', value: summary.document_count, tone: 'bg-white text-slate-900 border border-slate-200' },
    { label: 'Open Work Orders', value: summary.open_work_orders, tone: 'bg-amber-50 text-amber-900 border border-amber-200' },
    { label: 'In Progress', value: summary.in_progress_work_orders, tone: 'bg-sky-50 text-sky-900 border border-sky-200' },
    { label: 'PLC Events (24h)', value: summary.plc_events_24h, tone: 'bg-rose-50 text-rose-900 border border-rose-200' },
    { label: '5 Whys Ready', value: summary.five_whys_ready, tone: 'bg-emerald-50 text-emerald-900 border border-emerald-200' },
  ] : [];

  return (
    <div className="p-4 max-w-6xl mx-auto">
      <div className="flex flex-col gap-2 mb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Demo Reports</h1>
          <p className="text-sm text-slate-500">Operational snapshot for assets, downtime, PLC activity, and RCA coverage.</p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-slate-500">Window</span>
          {DAY_OPTIONS.map(option => (
            <button
              key={option}
              onClick={() => setDays(option)}
              className={`px-3 py-1.5 rounded-lg text-sm font-medium ${
                days === option ? 'bg-slate-900 text-white' : 'bg-white border border-slate-200 text-slate-600'
              }`}
            >
              {option}d
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-3 mb-6 sm:grid-cols-2 xl:grid-cols-3">
        {summaryLoading && Array.from({ length: 6 }).map((_, index) => (
          <div key={index} className="h-28 rounded-2xl bg-slate-200 animate-pulse" />
        ))}
        {!summaryLoading && cards.map(card => (
          <div key={card.label} className={`rounded-2xl p-5 shadow-sm ${card.tone}`}>
            <p className="text-sm opacity-80">{card.label}</p>
            <p className="text-3xl font-bold mt-3">{card.value}</p>
          </div>
        ))}
      </div>

      <div className="grid gap-4 xl:grid-cols-[2fr_1fr]">
        <div className="bg-white border border-slate-200 rounded-2xl shadow-sm overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-100">
            <h2 className="text-lg font-semibold text-slate-900">Downtime by Asset</h2>
            <p className="text-sm text-slate-500">Sorted by cumulative downtime over the selected window.</p>
          </div>

          {downtimeLoading && <p className="p-5 text-sm text-slate-500">Loading downtime report…</p>}
          {!downtimeLoading && downtime && downtime.rows.length === 0 && (
            <p className="p-5 text-sm text-slate-500">No work-order downtime recorded in this window.</p>
          )}

          {!downtimeLoading && downtime && downtime.rows.length > 0 && (
            <div className="overflow-x-auto">
              <table className="min-w-full text-sm">
                <thead className="bg-slate-50 text-slate-500">
                  <tr>
                    <th className="text-left px-5 py-3 font-medium">Asset</th>
                    <th className="text-left px-5 py-3 font-medium">Work Orders</th>
                    <th className="text-left px-5 py-3 font-medium">Downtime</th>
                    <th className="text-left px-5 py-3 font-medium">5 Whys</th>
                  </tr>
                </thead>
                <tbody>
                  {downtime.rows.map(row => (
                    <tr key={row.asset_id} className="border-t border-slate-100">
                      <td className="px-5 py-3">
                        <div className="font-medium text-slate-900">{row.asset_name}</div>
                        <div className="text-xs text-slate-400 font-mono">{row.asset_id}</div>
                      </td>
                      <td className="px-5 py-3 text-slate-700">{row.work_order_count}</td>
                      <td className="px-5 py-3 text-slate-700">{fmtMinutes(row.total_downtime_minutes)}</td>
                      <td className="px-5 py-3 text-slate-700">{row.five_whys_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="bg-slate-900 text-white rounded-2xl shadow-sm p-5">
          <h2 className="text-lg font-semibold">Demo Readout</h2>
          <div className="mt-4 space-y-4 text-sm text-slate-200">
            <div>
              <p className="text-slate-400 uppercase tracking-wide text-xs">Selected window</p>
              <p className="mt-1">{days} day operational review</p>
            </div>
            <div>
              <p className="text-slate-400 uppercase tracking-wide text-xs">Total downtime</p>
              <p className="mt-1 text-2xl font-bold text-white">
                {downtime ? fmtMinutes(downtime.total_downtime_minutes) : '—'}
              </p>
            </div>
            <div>
              <p className="text-slate-400 uppercase tracking-wide text-xs">Completed work orders (7d)</p>
              <p className="mt-1 text-xl font-semibold text-white">{summary?.completed_work_orders_7d ?? '—'}</p>
            </div>
            <div>
              <p className="text-slate-400 uppercase tracking-wide text-xs">Use in demo</p>
              <p className="mt-1">Open this page after triggering PLC faults to show how fault traffic, work orders, documents, and RCA outputs connect in one operator view.</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
