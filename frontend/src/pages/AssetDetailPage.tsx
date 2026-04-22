import { useState, useRef } from 'react';
import { useParams, Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { getAsset, getAssetWorkOrders, getAssetDocuments, getQrCodeUrl, reindexDocuments, uploadDocument } from '../api/assets';
import { createWorkOrder } from '../api/workOrders';
import type { WorkOrderStatus } from '../types';

const STATUS_COLORS: Record<WorkOrderStatus, string> = {
  open: 'bg-yellow-100 text-yellow-800',
  in_progress: 'bg-blue-100 text-blue-800',
  completed: 'bg-green-100 text-green-800',
  closed: 'bg-gray-100 text-gray-600',
};

export default function AssetDetailPage() {
  const { assetId = '' } = useParams<{ assetId: string }>();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<'workorders' | 'documents'>('workorders');
  const [showWOForm, setShowWOForm] = useState(false);
  const [woForm, setWoForm] = useState({ wo_id: '', description: '' });
  const [woError, setWoError] = useState('');
  const [uploadDocType, setUploadDocType] = useState('other');
  const [uploadError, setUploadError] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);

  const { data: asset, isLoading } = useQuery({
    queryKey: ['asset', assetId],
    queryFn: () => getAsset(assetId),
    enabled: !!assetId,
  });

  const { data: workOrders = [] } = useQuery({
    queryKey: ['asset-wos', assetId],
    queryFn: () => getAssetWorkOrders(assetId),
    enabled: !!assetId,
  });

  const { data: documents = [] } = useQuery({
    queryKey: ['asset-docs', assetId],
    queryFn: () => getAssetDocuments(assetId),
    enabled: !!assetId && tab === 'documents',
  });

  const uploadMutation = useMutation({
    mutationFn: (file: File) => uploadDocument(assetId, file, uploadDocType),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['asset-docs', assetId] });
      setUploadError('');
      if (fileInputRef.current) fileInputRef.current.value = '';
    },
    onError: () => setUploadError('Upload failed. Check file type and try again.'),
  });

  const createWOMutation = useMutation({
    mutationFn: () => createWorkOrder({
      wo_id: woForm.wo_id,
      asset_id: asset!.id,
      description: woForm.description,
    } as Parameters<typeof createWorkOrder>[0]),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['asset-wos', assetId] });
      setShowWOForm(false);
      setWoForm({ wo_id: '', description: '' });
      setWoError('');
    },
    onError: () => setWoError('Failed to create work order'),
  });

  const reindexMutation = useMutation({
    mutationFn: () => reindexDocuments(assetId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['asset-docs', assetId] });
      setUploadError('');
    },
    onError: () => setUploadError('Failed to queue document reindexing.'),
  });

  if (isLoading) return <p className="p-8 text-center text-gray-500">Loading…</p>;
  if (!asset) return <p className="p-8 text-center text-red-500">Asset not found.</p>;

  return (
    <div className="p-4 max-w-4xl mx-auto">
      <Link to="/assets" className="text-blue-600 text-sm mb-3 inline-block">← Assets</Link>

      <div className="bg-white border border-gray-200 rounded-xl p-4 mb-4 shadow-sm">
        <div className="flex items-start justify-between gap-4">
          <div className="flex-1">
            <h1 className="text-2xl font-bold text-gray-900">{asset.name}</h1>
            <p className="text-sm font-mono text-gray-400 mt-0.5">{asset.asset_id}</p>
            {asset.location && <p className="text-sm text-gray-600 mt-1">📍 {asset.location}</p>}
            {asset.description && <p className="text-sm text-gray-500 mt-2">{asset.description}</p>}
            {asset.plc_ip_address && (
              <p className="text-xs text-gray-400 mt-2 font-mono">PLC: {asset.plc_ip_address}</p>
            )}
          </div>
          <div className="flex-shrink-0">
            <img
              src={getQrCodeUrl(assetId)}
              alt={`QR code for ${asset.asset_id}`}
              className="w-28 h-28 border border-gray-200 rounded-lg"
            />
            <p className="text-xs text-gray-400 text-center mt-1">Scan to open</p>
          </div>
        </div>
      </div>

      <div className="flex gap-1 mb-4">
        {(['workorders', 'documents'] as const).map(t => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              tab === t ? 'bg-blue-900 text-white' : 'bg-white border border-gray-200 text-gray-700 hover:bg-gray-50'
            }`}
          >
            {t === 'workorders' ? `Work Orders (${workOrders.length})` : 'Documents'}
          </button>
        ))}
      </div>

      {tab === 'workorders' && (
        <div>
          <div className="flex justify-end mb-3">
            <button
              onClick={() => setShowWOForm(!showWOForm)}
              className="bg-blue-900 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-800"
            >
              {showWOForm ? 'Cancel' : '+ New Work Order'}
            </button>
          </div>

          {showWOForm && (
            <div className="bg-white border border-gray-200 rounded-xl p-4 mb-3 shadow-sm">
              {woError && <p className="text-red-600 text-sm mb-2">{woError}</p>}
              <div className="grid gap-3">
                <div>
                  <label className="block text-xs text-gray-500 mb-1">Work Order ID</label>
                  <input
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                    placeholder="WO-2026-001"
                    value={woForm.wo_id}
                    onChange={e => setWoForm(f => ({ ...f, wo_id: e.target.value }))}
                  />
                </div>
                <div>
                  <label className="block text-xs text-gray-500 mb-1">Description</label>
                  <textarea
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                    rows={3}
                    value={woForm.description}
                    onChange={e => setWoForm(f => ({ ...f, description: e.target.value }))}
                  />
                </div>
              </div>
              <button
                onClick={() => createWOMutation.mutate()}
                disabled={createWOMutation.isPending || !woForm.wo_id}
                className="mt-3 bg-blue-900 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-800 disabled:opacity-50"
              >
                {createWOMutation.isPending ? 'Creating…' : 'Create Work Order'}
              </button>
            </div>
          )}

          <div className="space-y-2">
            {workOrders.map(wo => (
              <Link
                key={wo.id}
                to={`/assets/${assetId}/work-orders/${wo.wo_id}`}
                className="flex items-center justify-between bg-white border border-gray-200 rounded-xl p-4 hover:border-blue-400 hover:shadow-sm transition-all"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-gray-900 text-sm">{wo.wo_id}</span>
                    <span className={`px-2 py-0.5 text-xs rounded-full ${STATUS_COLORS[wo.status]}`}>
                      {wo.status.replace('_', ' ')}
                    </span>
                    {wo.five_whys_triggered && (
                      <span className="px-2 py-0.5 text-xs rounded-full bg-red-100 text-red-700">5 Whys</span>
                    )}
                  </div>
                  {wo.description && (
                    <p className="text-xs text-gray-500 mt-1 truncate max-w-xs">{wo.description}</p>
                  )}
                </div>
                <span className="text-gray-400">›</span>
              </Link>
            ))}
            {workOrders.length === 0 && (
              <p className="text-center text-gray-400 py-8">No work orders yet.</p>
            )}
          </div>
        </div>
      )}

      {tab === 'documents' && (
        <div>
          {/* Upload UI */}
          <div className="bg-white border border-gray-200 rounded-xl p-4 mb-4 shadow-sm">
            <h3 className="text-sm font-semibold text-gray-700 mb-3">Upload Document</h3>
            {uploadError && <p className="text-red-600 text-xs mb-2">{uploadError}</p>}
            <div className="flex flex-col sm:flex-row gap-2">
              <select
                value={uploadDocType}
                onChange={e => setUploadDocType(e.target.value)}
                className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="manual">Manual</option>
                <option value="electrical_drawing">Electrical Drawing</option>
                <option value="mechanical_drawing">Mechanical Drawing</option>
                <option value="work_instruction">Work Instruction</option>
                <option value="safety_document">Safety Document</option>
                <option value="past_work_order">Past Work Order</option>
                <option value="other">Other</option>
              </select>
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,application/pdf"
                className="flex-1 text-sm text-gray-600 file:mr-3 file:py-2 file:px-3 file:rounded-lg file:border-0 file:text-sm file:font-medium file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
                onChange={e => {
                  const file = e.target.files?.[0];
                  if (file) uploadMutation.mutate(file);
                }}
              />
              {uploadMutation.isPending && (
                <span className="text-xs text-gray-500 self-center">Uploading…</span>
              )}
              <button
                onClick={() => reindexMutation.mutate()}
                disabled={reindexMutation.isPending}
                className="border border-gray-300 text-gray-700 px-3 py-2 rounded-lg text-sm font-medium hover:bg-gray-50 disabled:opacity-50"
              >
                {reindexMutation.isPending ? 'Reindexing…' : 'Reindex Docs'}
              </button>
            </div>
          </div>

          {/* Document list */}
          <div className="space-y-2">
            {documents.map(doc => (
              <a
                key={doc.id}
                href={`/api/v1/documents/${doc.id}/download`}
                target="_blank"
                rel="noreferrer"
                className="flex items-center justify-between bg-white border border-gray-200 rounded-xl p-4 hover:border-blue-400 hover:shadow-sm transition-all"
              >
                <div>
                  <p className="font-medium text-sm text-gray-900">{doc.title}</p>
                  <p className="text-xs text-gray-400 mt-0.5">
                    {doc.doc_type.replace(/_/g, ' ')}
                    {doc.file_size_bytes ? ` · ${(doc.file_size_bytes / 1024).toFixed(1)} KB` : ''}
                    {doc.indexed_at ? ' · indexed' : ' · pending index'}
                  </p>
                </div>
                <span className="text-blue-600 text-sm">↓</span>
              </a>
            ))}
            {documents.length === 0 && (
              <p className="text-center text-gray-400 py-8">No documents yet.</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
