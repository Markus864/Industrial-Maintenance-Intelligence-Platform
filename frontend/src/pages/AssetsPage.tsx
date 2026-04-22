import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { listAssets, createAsset } from '../api/assets';
import type { CreateAssetPayload } from '../types';

const EMPTY_FORM: CreateAssetPayload = {
  asset_id: '', name: '', location: '', description: '', plc_ip_address: '',
};

export default function AssetsPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState<CreateAssetPayload>(EMPTY_FORM);
  const [formError, setFormError] = useState('');

  const { data: assets = [], isLoading, error } = useQuery({
    queryKey: ['assets'],
    queryFn: listAssets,
  });

  const mutation = useMutation({
    mutationFn: createAsset,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['assets'] });
      setShowForm(false);
      setForm(EMPTY_FORM);
      setFormError('');
    },
    onError: (err: unknown) => {
      const msg = err instanceof Error ? err.message : 'Failed to create asset';
      setFormError(msg);
    },
  });

  const filtered = assets.filter(a =>
    a.name.toLowerCase().includes(search.toLowerCase()) ||
    (a.location ?? '').toLowerCase().includes(search.toLowerCase()) ||
    a.asset_id.toLowerCase().includes(search.toLowerCase())
  );

  const statusBadge = (active: boolean) => active
    ? <span className="px-2 py-0.5 text-xs rounded-full bg-green-100 text-green-800">Active</span>
    : <span className="px-2 py-0.5 text-xs rounded-full bg-red-100 text-red-800">Inactive</span>;

  return (
    <div className="p-4 max-w-4xl mx-auto">
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-2xl font-bold text-gray-900">Assets</h1>
        <button
          onClick={() => setShowForm(!showForm)}
          className="bg-blue-900 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-800"
        >
          {showForm ? 'Cancel' : '+ New Asset'}
        </button>
      </div>

      {showForm && (
        <div className="bg-white border border-gray-200 rounded-xl p-4 mb-4 shadow-sm">
          <h2 className="text-lg font-semibold mb-3">New Asset</h2>
          {formError && <p className="text-red-600 text-sm mb-2">{formError}</p>}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {([
              ['asset_id', 'Asset ID (e.g. MACHINE-001)', 'text'],
              ['name', 'Name', 'text'],
              ['location', 'Location', 'text'],
              ['description', 'Description', 'text'],
              ['plc_ip_address', 'PLC IP Address', 'text'],
            ] as [keyof CreateAssetPayload, string, string][]).map(([field, label]) => (
              <div key={field}>
                <label className="block text-xs text-gray-500 mb-1">{label}</label>
                <input
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                  value={form[field] as string ?? ''}
                  onChange={e => setForm(f => ({ ...f, [field]: e.target.value }))}
                />
              </div>
            ))}
          </div>
          <button
            onClick={() => mutation.mutate(form)}
            disabled={mutation.isPending || !form.asset_id || !form.name}
            className="mt-3 bg-blue-900 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-800 disabled:opacity-50"
          >
            {mutation.isPending ? 'Creating…' : 'Create Asset'}
          </button>
        </div>
      )}

      <input
        type="text"
        placeholder="Search by name, location, or ID…"
        value={search}
        onChange={e => setSearch(e.target.value)}
        className="w-full border border-gray-300 rounded-lg px-4 py-2 text-sm mb-4 focus:outline-none focus:ring-2 focus:ring-blue-500"
      />

      {isLoading && <p className="text-gray-500 text-sm text-center py-8">Loading assets…</p>}
      {error && <p className="text-red-600 text-sm text-center py-4">Failed to load assets.</p>}

      <div className="space-y-2">
        {filtered.map(asset => (
          <Link
            key={asset.id}
            to={`/assets/${asset.asset_id}`}  // asset_id is the string key e.g. MACHINE-001
            className="flex items-center justify-between bg-white border border-gray-200 rounded-xl p-4 hover:border-blue-400 hover:shadow-sm transition-all"
          >
            <div>
              <div className="flex items-center gap-2">
                <span className="font-semibold text-gray-900">{asset.name}</span>
                <span className="text-xs text-gray-400 font-mono">{asset.asset_id}</span>
              </div>
              {asset.location && (
                <p className="text-sm text-gray-500 mt-0.5">{asset.location}</p>
              )}
            </div>
            <div className="flex items-center gap-2">
              {statusBadge(asset.is_active)}
              <span className="text-gray-400">›</span>
            </div>
          </Link>
        ))}
        {!isLoading && filtered.length === 0 && (
          <p className="text-center text-gray-400 py-12">No assets found.</p>
        )}
      </div>
    </div>
  );
}
