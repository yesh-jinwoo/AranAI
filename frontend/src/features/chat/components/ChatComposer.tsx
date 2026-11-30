import { useEffect, useRef, useState } from 'react';
import { AlertTriangle, ArrowUp, Loader2, Plus } from 'lucide-react';
import { detectSensitiveInput } from '@/lib/sensitiveInput';
import { cn } from '@/lib/cn';

const MAX_LENGTH = 2000;

export function ChatComposer({
  onSend,
  suggestions,
  disabled,
  placeholder = 'Message ARAN AI…',
  value: controlledValue,
  onValueChange,
  onAttach,
  attaching,
  attachedCount,
}: {
  onSend: (value: string) => void | Promise<void>;
  suggestions: string[];
  disabled?: boolean;
  placeholder?: string;
  value?: string;
  onValueChange?: (value: string) => void;
  onAttach?: () => void;
  attaching?: boolean;
  attachedCount?: number;
}) {
  const [internalValue, setInternalValue] = useState('');
  const value = controlledValue ?? internalValue;
  const setValue = (next: string) => {
    if (onValueChange) onValueChange(next);
    else setInternalValue(next);
  };

  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const warning = detectSensitiveInput(value);
  const tooLong = value.length > MAX_LENGTH;
  const canSend = Boolean(value.trim()) && !disabled && !tooLong && !warning;

  useEffect(() => {
    const node = textareaRef.current;
    if (!node) return;
    node.style.height = 'auto';
    node.style.height = `${Math.min(node.scrollHeight, 200)}px`;
  }, [value]);

  async function submit() {
    const text = value.trim();
    if (!text || !canSend) return;
    setValue('');
    await onSend(text);
    textareaRef.current?.focus();
  }

  return (
    <div className="bg-white px-3 pt-1 pb-2.5 sm:px-4 sm:pb-3">
      <div className="mx-auto w-full max-w-3xl">
        {suggestions.length > 0 ? (
          <div className="mb-2 flex flex-wrap gap-1.5" aria-label="Suggested replies">
            {suggestions.map((suggestion) => (
              <button
                key={suggestion}
                type="button"
                disabled={disabled}
                onClick={() => {
                  setValue(suggestion);
                  textareaRef.current?.focus();
                }}
                className="rounded-full border border-line bg-white px-3 py-1.5 text-[12px] text-ink-2 transition-colors hover:bg-base-2 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink disabled:opacity-50"
              >
                {suggestion}
              </button>
            ))}
          </div>
        ) : null}

        <div
          className={cn(
            'rounded-[22px] border bg-white shadow-[0_2px_12px_rgba(0,0,0,0.05)] transition-[border-color,box-shadow] focus-within:shadow-[0_4px_20px_rgba(0,0,0,0.07)]',
            warning
              ? 'border-warn/50 focus-within:border-warn/60'
              : 'border-line focus-within:border-line-strong',
          )}
        >
          <label htmlFor="chat-input" className="sr-only">
            Message the reporting assistant
          </label>
          <textarea
            ref={textareaRef}
            id="chat-input"
            value={value}
            onChange={(event) => setValue(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault();
                void submit();
              }
            }}
            rows={1}
            placeholder={placeholder}
            aria-describedby={warning ? 'chat-sensitive-warning' : undefined}
            aria-invalid={Boolean(warning) || undefined}
            className="max-h-[200px] min-h-[52px] w-full resize-none bg-transparent px-4 pt-3.5 pb-1 text-[14px] leading-relaxed text-ink placeholder:text-ink-3/80 focus:outline-none"
          />

          <div className="flex items-center justify-between gap-2 px-2 pb-2">
            <div className="flex min-w-0 items-center gap-1.5">
              {onAttach ? (
                <button
                  type="button"
                  onClick={onAttach}
                  disabled={disabled || attaching}
                  aria-label="Attach non-sensitive evidence"
                  title="Attach screenshots or PDFs. Mask OTPs, PINs and full card numbers first."
                  className="grid size-8 place-items-center rounded-full text-ink-2 transition-colors hover:bg-elevated hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink disabled:opacity-50"
                >
                  {attaching ? (
                    <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                  ) : (
                    <Plus className="size-4.5" aria-hidden="true" />
                  )}
                </button>
              ) : null}
              {typeof attachedCount === 'number' && attachedCount > 0 ? (
                <span className="rounded-full border border-line bg-base-2 px-2 py-0.5 text-[10.5px] text-ink-3">
                  {attachedCount} file{attachedCount === 1 ? '' : 's'}
                </span>
              ) : null}
              <p className="hidden truncate text-[10.5px] text-ink-3 sm:block">
                Enter to send · Shift + Enter for a new line
              </p>
            </div>

            <div className="flex shrink-0 items-center gap-2">
              {value.length > 1600 ? (
                <span className={cn('text-[10px]', tooLong ? 'text-danger' : 'text-ink-3')}>
                  {value.length}/{MAX_LENGTH}
                </span>
              ) : null}
              <button
                type="button"
                onClick={() => void submit()}
                disabled={!canSend}
                aria-label="Send message"
                className="grid size-8 place-items-center rounded-full bg-ink text-white transition-colors hover:bg-black focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:bg-line disabled:text-ink-3"
              >
                <ArrowUp className="size-4" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>

        {warning ? (
          <p
            id="chat-sensitive-warning"
            className="mt-2 flex items-start justify-center gap-1.5 text-center text-[11px] leading-relaxed text-warn"
            role="alert"
          >
            <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
            {warning.label}
          </p>
        ) : null}

        <p className="mt-2 text-center text-[10.5px] leading-relaxed text-ink-3">
          Never share passwords, OTPs, UPI PINs or complete card details.
        </p>
      </div>
    </div>
  );
}
