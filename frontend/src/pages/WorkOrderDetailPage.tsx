import { useState, useRef, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { getWorkOrder, signOn, signOff, submitCorrectiveAction } from '../api/workOrders';
import { sendChat, refineCorrectiveAction, getFiveWhys, triggerFiveWhys } from '../api/chatbot';
import type { WorkOrderStatus, ChatMessage } from '../types';

const STATUS_COLORS: Record<WorkOrderStatus, string> = {
  open: 'bg-yellow-100 text-yellow-800',
  in_progress: 'bg-blue-100 text-blue-800',
  completed: 'bg-green-100 text-green-800',
  closed: 'bg-gray-100 text-gray-600',
};

function fmtDate(s: string | null) {
  if (!s) return '—';
  return new Date(s).toLocaleString();
}

export default function WorkOrderDetailPage() {
  const { assetId = '', woId = '' } = useParams<{ assetId: string; woId: string }>();
  const queryClient = useQueryClient();
  const [corrective, setCorrective] = useState('');
  const [actionError, setActionError] = useState('');

  // AI chat state
  const [tab, setTab] = useState<'actions' | 'ai' | 'fivewhys'>('actions');
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [chatInput, setChatInput] = useState('');
  const [chatError, setChatError] = useState('');
  const [refineError, setRefineError] = useState('');
  const chatBottomRef = useRef<HTMLDivElement>(null);

  const { data: wo, isLoading } = useQuery({
    queryKey: ['work-order', woId],
    queryFn: () => getWorkOrder(woId),
    enabled: !!woId,
  });

  const { data: fiveWhys, refetch: refetchFiveWhys } = useQuery({
    queryKey: ['five-whys', woId],
    queryFn: () => getFiveWhys(woId),
    enabled: tab === 'fivewhys' && !!woId,
    retry: false,
  });

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['work-order', woId] });

  function apiErrMsg(err: unknown, fallback: string): string {
    if (err && typeof err === 'object' && 'response' in err) {
      const r = (err as { response?: { data?: { detail?: string } } }).response;
      if (r?.data?.detail) return r.data.detail;
    }
    return fallback;
  }

  const signOnMutation = useMutation({
    mutationFn: () => signOn(woId),
    onSuccess: invalidate,
    onError: (err) => setActionError(apiErrMsg(err, 'Failed to sign on')),
  });

  const signOffMutation = useMutation({
    mutationFn: () => signOff(woId, { corrective_action: corrective }),
    onSuccess: invalidate,
    onError: (err) => setActionError(apiErrMsg(err, 'Failed to sign off')),
  });

  const correctiveMutation = useMutation({
    mutationFn: () => submitCorrectiveAction(woId, corrective),
    onSuccess: () => { invalidate(); setActionError(''); },
    onError: (err) => setActionError(apiErrMsg(err, 'Failed to save corrective action')),
  });

  const chatMutation = useMutation({
    mutationFn: (msgs: ChatMessage[]) => sendChat(wo!.id, msgs),
    onSuccess: (data) => {
      setChatMessages(prev => [...prev, { role: 'assistant', content: data.message, citations: data.citations }]);
      setChatError('');
    },
    onError: () => setChatError('AI request failed. Check Gemini API configuration.'),
  });

  const refineMutation = useMutation({
    mutationFn: () => refineCorrectiveAction(wo!.id, corrective || wo?.corrective_action_raw || ''),
    onSuccess: (data) => {
      setCorrective(data.refined);
      invalidate();
      setRefineError('');
    },
    onError: () => setRefineError('AI refinement failed.'),
  });

  const triggerFWMutation = useMutation({
    mutationFn: () => triggerFiveWhys(woId),
    onSuccess: () => setTimeout(() => refetchFiveWhys(), 5000),
  });

  useEffect(() => {
    chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatMessages]);

  function handleSendChat() {
    if (!chatInput.trim() || !wo) return;
    const newMsg: ChatMessage = { role: 'user', content: chatInput.trim() };
    const updatedMsgs = [...chatMessages, newMsg];
    setChatMessages(updatedMsgs);
    setChatInput('');
    chatMutation.mutate(updatedMsgs);
  }

  if (isLoading) return <p className="p-8 text-center text-gray-500">Loading…</p>;
  if (!wo) return <p className="p-8 text-center text-red-500">Work order not found.</p>;

  const canSignOn = wo.status === 'open' && !wo.sign_on_at;
  const canSignOff = wo.status === 'in_progress' && wo.sign_on_at && !wo.sign_off_at;

  return (
    <div className="p-4 max-w-2xl mx-auto">
      <Link to={`/assets/${assetId}`} className="text-blue-600 text-sm mb-3 inline-block">← Asset</Link>

      {/* Header */}
      <div className="bg-white border border-gray-200 rounded-xl p-4 mb-4 shadow-sm">
        <div className="flex items-center gap-2 mb-2">
          <h1 className="text-xl font-bold text-gray-900">{wo.wo_id}</h1>
          <span className={`px-2 py-0.5 text-xs rounded-full ${STATUS_COLORS[wo.status]}`}>
            {wo.status.replace('_', ' ')}
          </span>
          {wo.five_whys_triggered && (
            <span className="px-2 py-0.5 text-xs rounded-full bg-red-100 text-red-700">5 Whys</span>
          )}
        </div>
        {wo.description && <p className="text-sm text-gray-600">{wo.description}</p>}
      </div>

      {/* Timeline */}
      <div className="bg-white border border-gray-200 rounded-xl p-4 mb-4 shadow-sm">
        <h2 className="text-sm font-semibold text-gray-700 mb-3">Timeline</h2>
        <div className="grid grid-cols-2 gap-3 text-sm">
          <div><p className="text-xs text-gray-400">Sign On</p><p className="text-gray-800 font-medium">{fmtDate(wo.sign_on_at)}</p></div>
          <div><p className="text-xs text-gray-400">Sign Off</p><p className="text-gray-800 font-medium">{fmtDate(wo.sign_off_at)}</p></div>
          <div><p className="text-xs text-gray-400">Downtime</p><p className="text-gray-800 font-medium">{wo.downtime_minutes != null ? `${wo.downtime_minutes} min` : '—'}</p></div>
          <div><p className="text-xs text-gray-400">Created</p><p className="text-gray-800 font-medium">{fmtDate(wo.created_at)}</p></div>
        </div>
      </div>

      {/* Tab bar */}
      <div className="flex gap-1 mb-4">
        {(['actions', 'ai', 'fivewhys'] as const).map(t => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              tab === t ? 'bg-blue-900 text-white' : 'bg-white border border-gray-200 text-gray-700 hover:bg-gray-50'
            }`}
          >
            {t === 'actions' ? 'Actions' : t === 'ai' ? 'AI Assistant' : '5 Whys RCA'}
          </button>
        ))}
      </div>

      {/* Actions tab */}
      {tab === 'actions' && (
        <div>
          {actionError && <p className="text-red-600 text-sm mb-3 px-1">{actionError}</p>}

          {canSignOn && (
            <button
              onClick={() => { setActionError(''); signOnMutation.mutate(); }}
              disabled={signOnMutation.isPending}
              className="w-full bg-blue-900 text-white py-3 rounded-xl font-semibold hover:bg-blue-800 disabled:opacity-50 mb-4"
            >
              {signOnMutation.isPending ? 'Signing On…' : 'Sign On to Work Order'}
            </button>
          )}

          {(canSignOff || wo.status === 'in_progress') && (
            <div className="bg-white border border-gray-200 rounded-xl p-4 mb-4 shadow-sm">
              <h2 className="text-sm font-semibold text-gray-700 mb-2">Corrective Action</h2>
              <textarea
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 mb-2"
                rows={4}
                placeholder="Describe what was done to resolve the issue…"
                value={corrective || wo.corrective_action_raw || ''}
                onChange={e => setCorrective(e.target.value)}
              />
              {refineError && <p className="text-red-600 text-xs mb-2">{refineError}</p>}
              <div className="flex gap-2 flex-wrap">
                {canSignOff && (
                  <button
                    onClick={() => { setActionError(''); signOffMutation.mutate(); }}
                    disabled={signOffMutation.isPending}
                    className="flex-1 bg-green-700 text-white py-2.5 rounded-xl font-semibold hover:bg-green-600 disabled:opacity-50 text-sm"
                  >
                    {signOffMutation.isPending ? 'Signing Off…' : 'Sign Off & Complete'}
                  </button>
                )}
                <button
                  onClick={() => { setActionError(''); correctiveMutation.mutate(); }}
                  disabled={correctiveMutation.isPending || !corrective}
                  className="flex-1 border border-gray-300 text-gray-700 py-2.5 rounded-xl font-medium hover:bg-gray-50 disabled:opacity-50 text-sm"
                >
                  Save Notes
                </button>
                <button
                  onClick={() => refineMutation.mutate()}
                  disabled={refineMutation.isPending || !(corrective || wo.corrective_action_raw)}
                  className="flex-1 border border-blue-300 text-blue-700 py-2.5 rounded-xl font-medium hover:bg-blue-50 disabled:opacity-50 text-sm"
                  title="Let AI rewrite your notes into a professional corrective action report"
                >
                  {refineMutation.isPending ? 'Refining…' : 'AI Refine'}
                </button>
              </div>
            </div>
          )}

          {wo.corrective_action_raw && wo.status !== 'in_progress' && (
            <div className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm">
              <h2 className="text-sm font-semibold text-gray-700 mb-2">Corrective Action</h2>
              <p className="text-sm text-gray-700 whitespace-pre-wrap">{wo.corrective_action_raw}</p>
              {wo.corrective_action_refined && (
                <>
                  <h3 className="text-xs font-semibold text-blue-700 mt-3 mb-1">AI Refined</h3>
                  <p className="text-sm text-gray-700 whitespace-pre-wrap">{wo.corrective_action_refined}</p>
                </>
              )}
            </div>
          )}
        </div>
      )}

      {/* AI Assistant tab */}
      {tab === 'ai' && (
        <div className="bg-white border border-gray-200 rounded-xl shadow-sm flex flex-col" style={{ height: '60vh' }}>
          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {chatMessages.length === 0 && (
              <p className="text-center text-gray-400 text-sm pt-8">
                Ask anything about this work order — fault diagnosis, repair steps, documentation…
              </p>
            )}
            {chatMessages.map((msg, i) => (
              <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-xs sm:max-w-sm rounded-xl px-3 py-2 text-sm whitespace-pre-wrap ${
                  msg.role === 'user'
                    ? 'bg-blue-900 text-white rounded-br-none'
                    : 'bg-gray-100 text-gray-800 rounded-bl-none'
                }`}>
                  {msg.content}
                  {msg.role === 'assistant' && msg.citations && msg.citations.length > 0 && (
                    <div className="mt-3 pt-2 border-t border-gray-300 space-y-1">
                      <p className="text-[10px] uppercase tracking-wide text-gray-500">Sources</p>
                      {msg.citations.map((citation, index) => (
                        <div key={`${citation.kind}-${citation.title}-${index}`} className="text-[11px] text-gray-600">
                          <span className="font-semibold">{citation.title}</span>
                          <span> · {citation.kind.replace('_', ' ')} · {citation.detail}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
            {chatMutation.isPending && (
              <div className="flex justify-start">
                <div className="bg-gray-100 text-gray-500 rounded-xl rounded-bl-none px-3 py-2 text-sm">Thinking…</div>
              </div>
            )}
            <div ref={chatBottomRef} />
          </div>
          {chatError && <p className="text-red-600 text-xs px-4 pb-1">{chatError}</p>}
          <div className="border-t border-gray-100 p-3 flex gap-2">
            <input
              className="flex-1 border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="Ask the AI assistant…"
              value={chatInput}
              onChange={e => setChatInput(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSendChat(); } }}
              disabled={chatMutation.isPending}
            />
            <button
              onClick={handleSendChat}
              disabled={chatMutation.isPending || !chatInput.trim()}
              className="bg-blue-900 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-800 disabled:opacity-50"
            >
              Send
            </button>
          </div>
        </div>
      )}

      {/* 5 Whys tab */}
      {tab === 'fivewhys' && (
        <div>
          {!fiveWhys && (
            <div className="bg-white border border-gray-200 rounded-xl p-6 text-center shadow-sm">
              <p className="text-gray-500 text-sm mb-4">
                {wo.five_whys_triggered
                  ? 'The 5 Whys analysis was triggered. It may still be processing.'
                  : 'No 5 Whys analysis yet. Triggered automatically when downtime exceeds 2 hours.'}
              </p>
              <button
                onClick={() => triggerFWMutation.mutate()}
                disabled={triggerFWMutation.isPending}
                className="bg-blue-900 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-800 disabled:opacity-50"
              >
                {triggerFWMutation.isPending ? 'Queuing…' : 'Generate Now'}
              </button>
              {triggerFWMutation.isSuccess && (
                <p className="text-green-600 text-xs mt-2">Queued — refresh in a few seconds</p>
              )}
            </div>
          )}
          {fiveWhys && (
            <div className="space-y-3">
              {(['why_1','why_2','why_3','why_4','why_5'] as const).map((key, i) => fiveWhys[key] && (
                <div key={key} className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm">
                  <p className="text-xs font-semibold text-blue-700 mb-1">Why {i + 1}</p>
                  <p className="text-sm text-gray-800">{fiveWhys[key]}</p>
                </div>
              ))}
              {fiveWhys.root_cause && (
                <div className="bg-red-50 border border-red-200 rounded-xl p-4 shadow-sm">
                  <p className="text-xs font-semibold text-red-700 mb-1">Root Cause</p>
                  <p className="text-sm text-gray-800">{fiveWhys.root_cause}</p>
                </div>
              )}
              {fiveWhys.corrective_action_recommendation && (
                <div className="bg-green-50 border border-green-200 rounded-xl p-4 shadow-sm">
                  <p className="text-xs font-semibold text-green-700 mb-1">Recommended Corrective Action</p>
                  <p className="text-sm text-gray-800">{fiveWhys.corrective_action_recommendation}</p>
                </div>
              )}
              <p className="text-xs text-gray-400 text-right pr-1">
                Generated by {fiveWhys.generated_by_model} · {new Date(fiveWhys.generated_at).toLocaleString()}
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
