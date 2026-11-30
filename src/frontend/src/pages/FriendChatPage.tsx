/**
 * src/frontend/src/pages/FriendChatPage.tsx
 * Trò chuyện với một bạn đồng hành (/friends/chat?id=<link_id>).
 * Tin mới được lấy lại mỗi vài giây khi trang đang mở; mở trang là đánh dấu đã đọc.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { MessageCircle, SendHorizontal } from 'lucide-react';
import { BUDDY_UNREAD_EVENT, buddyApi, type ChatMessage } from '../api/buddyApi';
import { EmptyState, Notice, btn, focusRing } from '../components/ui/kit';
import { normalizeAxiosError } from '../utils/apiError';

const POLL_MS = 5000;
const MAX_LEN = 500;

const timeLabel = (iso: string) => {
  const d = new Date(iso);
  const today = new Date();
  const hm = d.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
  return d.toDateString() === today.toDateString() ? hm : `${hm} ${d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' })}`;
};

export const FriendChatPage: React.FC = () => {
  const [params] = useSearchParams();
  const linkId = Number(params.get('id')) || 0;
  const [name, setName] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [status, setStatus] = useState<'loading' | 'ready' | 'missing'>('loading');
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const lastId = messages.length ? messages[messages.length - 1].id : 0;

  const merge = useCallback((incoming: ChatMessage[]) => {
    if (!incoming.length) return;
    setMessages((prev) => {
      const seen = new Set(prev.map((m) => m.id));
      return [...prev, ...incoming.filter((m) => !seen.has(m.id))];
    });
    window.dispatchEvent(new Event(BUDDY_UNREAD_EVENT));
  }, []);

  useEffect(() => {
    if (!linkId) {
      setStatus('missing');
      return;
    }
    const controller = new AbortController();
    buddyApi
      .messages(linkId, undefined, controller.signal)
      .then((chat) => {
        setName(chat.name);
        setMessages(chat.messages);
        setStatus('ready');
        window.dispatchEvent(new Event(BUDDY_UNREAD_EVENT));
      })
      .catch(() => {
        if (!controller.signal.aborted) setStatus('missing');
      });
    return () => controller.abort();
  }, [linkId]);

  // Lấy tin mới định kỳ khi trang đang hiển thị
  useEffect(() => {
    if (status !== 'ready') return;
    const timer = window.setInterval(() => {
      if (document.visibilityState !== 'visible') return;
      buddyApi.messages(linkId, lastId || undefined).then((chat) => merge(chat.messages)).catch(() => undefined);
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [status, linkId, lastId, merge]);

  // Luôn cuộn tới tin mới nhất (ô nhập cố định ở đáy nên cuộn hết trang)
  useEffect(() => {
    if (messages.length) window.scrollTo?.({ top: document.documentElement.scrollHeight });
  }, [messages.length]);

  const send = async () => {
    const body = text.trim();
    if (!body || sending) return;
    setSending(true);
    setError(null);
    try {
      const chat = await buddyApi.sendMessage(linkId, body);
      merge(chat.messages);
      setText('');
    } catch (err) {
      setError(normalizeAxiosError(err).message || 'Không gửi được tin nhắn, vui lòng thử lại.');
    } finally {
      setSending(false);
    }
  };

  if (status === 'missing') {
    return (
      <div className="mx-auto w-full max-w-lg py-6">
        <EmptyState
          icon={MessageCircle}
          title="Không mở được cuộc trò chuyện"
          description="Người này có thể không còn là bạn đồng hành của bạn."
          action={<Link to="/friends" className={btn.primary}>Về trang Bạn bè</Link>}
        />
      </div>
    );
  }

  return (
    <div className="mx-auto flex w-full max-w-lg flex-col gap-3 pb-8">
      <section aria-label={name ? `Trò chuyện với ${name}` : 'Trò chuyện'} className="rounded-3xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center gap-3 border-b border-slate-100 pb-3">
          <span aria-hidden="true" className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-nutri-selected text-sm font-bold text-nutri-primary ring-1 ring-nutri-border">
            {(name ?? '?').charAt(0).toUpperCase()}
          </span>
          <div className="min-w-0">
            <h1 className="truncate text-base font-bold text-slate-900">{name ?? 'Đang tải…'}</h1>
            <p className="text-xs text-slate-500">Chỉ hai bạn thấy cuộc trò chuyện này.</p>
          </div>
        </div>

        <ol aria-live="polite" aria-label="Các tin nhắn" className="mt-3 flex min-h-48 flex-col gap-2">
          {status === 'loading' && <li className="h-16 animate-pulse rounded-2xl bg-slate-100" aria-hidden="true" />}
          {status === 'ready' && messages.length === 0 && (
            <li className="m-auto max-w-xs py-8 text-center text-sm text-slate-500">Chưa có tin nhắn. Gửi lời chào để bắt đầu nhé!</li>
          )}
          {messages.map((m) => (
            <li key={m.id} className={`flex flex-col ${m.is_me ? 'items-end' : 'items-start'}`}>
              <span className="sr-only">{m.is_me ? 'Bạn' : name}:</span>
              <p
                className={`max-w-[80%] whitespace-pre-wrap break-words rounded-2xl px-4 py-2 text-sm leading-6 ${
                  m.is_me ? 'rounded-br-md bg-nutri-primary text-white' : 'rounded-bl-md bg-slate-100 text-slate-900'
                }`}
              >
                {m.body}
              </p>
              <span className="mt-0.5 px-1 text-xs text-slate-500">{timeLabel(m.created_at)}</span>
            </li>
          ))}
        </ol>
      </section>

      {/* Ô nhập cố định ở đáy màn hình (thanh điều hướng dưới được ẩn ở trang này) */}
      <form
        className="fixed inset-x-0 bottom-0 z-20 mx-auto w-full max-w-lg px-4 pb-[calc(0.75rem+env(safe-area-inset-bottom,0px))]"
        onSubmit={(e) => {
          e.preventDefault();
          void send();
        }}
      >
        {error && <div className="mb-2"><Notice kind="error">{error}</Notice></div>}
        <div className="flex items-end gap-2 rounded-3xl border border-slate-200 bg-white p-2 shadow-lg">
          <label htmlFor="chat-input" className="sr-only">Tin nhắn</label>
          <textarea
            id="chat-input"
            rows={1}
            value={text}
            maxLength={MAX_LEN}
            disabled={status !== 'ready'}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                void send();
              }
            }}
            placeholder="Nhắn tin…"
            className={`max-h-32 min-h-12 flex-1 resize-none rounded-2xl bg-transparent px-3 py-3 text-sm text-slate-900 placeholder:text-slate-500 ${focusRing}`}
          />
          <button
            type="submit"
            disabled={sending || !text.trim() || status !== 'ready'}
            aria-label="Gửi tin nhắn"
            className={`grid h-12 w-12 shrink-0 place-items-center rounded-full bg-nutri-primary text-white transition-colors hover:bg-nutri-dark disabled:opacity-50 ${focusRing}`}
          >
            <SendHorizontal className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
      </form>
    </div>
  );
};

export default FriendChatPage;
