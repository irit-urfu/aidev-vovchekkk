import { useEffect, useId, useRef, useState } from 'react';
import type { ReactElement, ReactNode, RefObject } from 'react';
import { t } from './i18n';
import {
  IconAlertCircle,
  IconAlertTriangle,
  IconCheckCircle,
  IconInfo,
  IconRefresh,
  IconTrash,
  IconWifi,
  IconX,
} from './icons';

export function Spinner(): ReactElement {
  return <span className="spinner" role="status" aria-label={t('loading')} />;
}

interface ButtonProps {
  children: ReactNode;
  onClick?: () => void;
  type?: 'button' | 'submit';
  variant?: 'primary' | 'outline' | 'ghost' | 'danger';
  size?: 'md' | 'sm';
  disabled?: boolean;
  loading?: boolean;
  block?: boolean;
  ariaLabel?: string;
}

export function Button(props: ButtonProps): ReactElement {
  const {
    children,
    onClick,
    type = 'button',
    variant = 'primary',
    size = 'md',
    disabled = false,
    loading = false,
    block = false,
    ariaLabel,
  } = props;
  const className = `btn btn--${variant}${size === 'sm' ? ' btn--sm' : ''}${block ? ' btn--block' : ''}`;
  return (
    <button
      type={type}
      className={className}
      onClick={onClick}
      disabled={disabled || loading}
      aria-label={ariaLabel}
    >
      {loading ? <Spinner /> : null}
      {children}
    </button>
  );
}

interface IconButtonProps {
  children: ReactNode;
  onClick?: () => void;
  ariaLabel: string;
  disabled?: boolean;
  small?: boolean;
  size?: 'md' | 'sm' | 'xs';
  variant?: 'ghost' | 'primary' | 'outline';
  type?: 'button' | 'submit';
}

export function IconButton(props: IconButtonProps): ReactElement {
  const {
    children,
    onClick,
    ariaLabel,
    disabled = false,
    small = false,
    size,
    variant = 'ghost',
    type = 'button',
  } = props;
  const resolved = size ?? (small ? 'xs' : 'sm');
  const cls = [
    'iconbtn',
    resolved === 'xs' ? 'iconbtn--xs' : resolved === 'md' ? 'iconbtn--md' : '',
    variant === 'primary' ? 'iconbtn--primary' : variant === 'outline' ? 'iconbtn--outline' : '',
  ]
    .filter(Boolean)
    .join(' ');
  return (
    <button type={type} className={cls} onClick={onClick} disabled={disabled} aria-label={ariaLabel}>
      {children}
    </button>
  );
}

interface TextFieldProps {
  label?: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  placeholder?: string;
  icon?: ReactNode;
  action?: ReactNode;
  required?: boolean;
  disabled?: boolean;
  hint?: string;
  error?: string;
  warning?: boolean;
  autoComplete?: string;
  inputMode?: 'text' | 'numeric' | 'decimal' | 'email';
  onBlur?: () => void;
}

export function TextField(props: TextFieldProps): ReactElement {
  const {
    label,
    value,
    onChange,
    type = 'text',
    placeholder,
    icon,
    action,
    required = false,
    disabled = false,
    hint,
    error,
    warning = false,
    autoComplete,
    inputMode,
    onBlur,
  } = props;
  const inputId = useId();
  const inputClass = [
    'input',
    error !== undefined ? 'input--error' : warning ? 'input--warning' : '',
    disabled ? 'input--disabled' : '',
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <div className="field">
      {label !== undefined ? (
        <label className="field__label" htmlFor={inputId}>
          {label}
        </label>
      ) : null}
      <span className={inputClass}>
        {icon !== undefined ? <span className="input__icon">{icon}</span> : null}
        <input
          id={inputId}
          type={type}
          value={value}
          placeholder={placeholder}
          required={required}
          disabled={disabled}
          autoComplete={autoComplete}
          inputMode={inputMode}
          aria-invalid={error !== undefined ? true : undefined}
          onChange={(event) => onChange(event.target.value)}
          onBlur={onBlur}
        />
        {action !== undefined ? <span className="input__action">{action}</span> : null}
      </span>
      {error !== undefined ? (
        <span className="field__error" role="alert">
          <IconAlertCircle size={14} className="field__error-icon" />
          <span>{error}</span>
        </span>
      ) : null}
      {error === undefined && hint !== undefined ? <span className="field__hint">{hint}</span> : null}
    </div>
  );
}

type AlertTone = 'error' | 'warning' | 'info' | 'success';

export function AlertBanner(props: {
  tone: AlertTone;
  children: ReactNode;
  actionLabel?: string;
  onAction?: () => void;
  fullWidth?: boolean;
}): ReactElement {
  const { tone, children, actionLabel, onAction, fullWidth = false } = props;
  const icon =
    tone === 'error' ? (
      <IconAlertCircle size={18} />
    ) : tone === 'warning' ? (
      <IconAlertTriangle size={18} />
    ) : tone === 'success' ? (
      <IconCheckCircle size={18} />
    ) : (
      <IconInfo size={18} />
    );

  return (
    <div
      className={`alert alert--${tone}${fullWidth ? ' alert--bar' : ''}`}
      role={tone === 'error' ? 'alert' : 'status'}
    >
      <span className="alert__icon">{icon}</span>
      <div className="alert__body">
        <div className="alert__text">{children}</div>
        {actionLabel !== undefined && onAction !== undefined ? (
          <button type="button" className="alert__action" onClick={onAction}>
            {actionLabel}
          </button>
        ) : null}
      </div>
    </div>
  );
}

export function OfflineBanner(props: { onRetry: () => void }): ReactElement {
  const { onRetry } = props;
  return (
    <div className="offline-bar" role="status">
      <span className="offline-bar__icon">
        <IconWifi size={18} />
      </span>
      <span className="offline-bar__text">{t('offlineBanner')}</span>
      <button type="button" className="offline-bar__btn" onClick={onRetry}>
        <IconRefresh size={16} />
        <span>{t('retryShort')}</span>
      </button>
    </div>
  );
}

export function StateCard(props: {
  icon: ReactNode;
  tone?: 'pine' | 'clay';
  title: string;
  body: string;
  action?: ReactNode;
  maxWidth?: number;
}): ReactElement {
  const { icon, tone = 'pine', title, body, action, maxWidth = 640 } = props;
  return (
    <div className="state-center">
      <div className="state-card" style={{ maxWidth }}>
        <span className={`state-card__icon state-card__icon--${tone}`}>{icon}</span>
        <h2 className="state-card__title">{title}</h2>
        <p className="state-card__body">{body}</p>
        {action !== undefined ? <div className="state-card__action">{action}</div> : null}
      </div>
    </div>
  );
}

export function PanelEmptyState(props: {
  icon: ReactNode;
  title: string;
  body: string;
  action?: ReactNode;
  compact?: boolean;
}): ReactElement {
  const { icon, title, body, action, compact = false } = props;
  return (
    <div className={compact ? 'panel-empty panel-empty--compact' : 'panel-empty'}>
      <span className="panel-empty__icon">{icon}</span>
      <div className="panel-empty__title">{title}</div>
      <div className="panel-empty__body">{body}</div>
      {action !== undefined ? <div className="panel-empty__action">{action}</div> : null}
    </div>
  );
}

export function TripCardSkeleton(): ReactElement {
  return (
    <div className="trip-skeleton" aria-hidden="true">
      <span className="skeleton skeleton--pulse" style={{ width: 90, height: 18 }} />
      <span className="skeleton skeleton--pulse" style={{ width: 260, maxWidth: '85%', height: 22 }} />
      <span className="skeleton skeleton--pulse" style={{ width: 200, maxWidth: '70%', height: 14 }} />
      <span className="skeleton skeleton--pulse" style={{ width: 140, height: 28 }} />
      <span className="skeleton skeleton--pulse" style={{ width: 110, height: 32 }} />
    </div>
  );
}

export function ActivityRowSkeleton(): ReactElement {
  return (
    <div className="activity-skeleton" aria-hidden="true">
      <span className="skeleton skeleton--pulse" style={{ width: 24, height: 24, borderRadius: 12 }} />
      <div className="stack stack--sm grow" style={{ gap: 6 }}>
        <span className="skeleton skeleton--pulse" style={{ width: 180, maxWidth: '75%', height: 14 }} />
        <span className="skeleton skeleton--pulse" style={{ width: 240, maxWidth: '90%', height: 10 }} />
      </div>
    </div>
  );
}

type BadgeTone = 'pine' | 'sand' | 'amber' | 'clay' | 'moss';

export function Badge(props: { children: ReactNode; tone?: BadgeTone }): ReactElement {
  const { children, tone = 'pine' } = props;
  return <span className={`badge badge--${tone}`}>{children}</span>;
}

export function Avatar(props: { name: string; owner?: boolean; muted?: boolean }): ReactElement {
  const { name, owner = false, muted = false } = props;
  const letter = name.trim().charAt(0).toUpperCase() || '?';
  const cls = muted ? 'avatar avatar--muted' : owner ? 'avatar avatar--owner' : 'avatar';
  return <span className={cls}>{letter}</span>;
}

export function Avatars(props: { names: string[]; ownerName?: string }): ReactElement {
  const { names, ownerName } = props;
  return (
    <span className="avatars">
      {names.map((name) => (
        <Avatar key={name} name={name} owner={name === ownerName} />
      ))}
    </span>
  );
}

interface ModalProps {
  title: string;
  subtitle?: string;
  badge?: ReactNode;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
  titleIsHeading?: boolean;
  maxWidth?: number;
  mobileFullscreen?: boolean;
  mobileTitle?: string;
}

function useDialogFocus(onClose: () => void, active = true): RefObject<HTMLDivElement> {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!active) {
      return;
    }
    const previouslyFocused = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const node = ref.current;
    if (node !== null) {
      const focusable = node.querySelectorAll<HTMLElement>(
        'button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [href], [tabindex]:not([tabindex="-1"])',
      );
      if (focusable.length > 0) {
        focusable[0].focus();
      } else {
        node.focus();
      }
    }
    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key === 'Escape') {
        event.preventDefault();
        onClose();
        return;
      }
      if (event.key !== 'Tab' || node === null) {
        return;
      }
      const focusable = Array.from(
        node.querySelectorAll<HTMLElement>(
          'button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [href], [tabindex]:not([tabindex="-1"])',
        ),
      );
      if (focusable.length === 0) {
        event.preventDefault();
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      previouslyFocused?.focus();
    };
  }, [active, onClose]);

  return ref;
}

export function Modal(props: ModalProps): ReactElement {
  const {
    title,
    subtitle,
    badge,
    onClose,
    children,
    footer,
    titleIsHeading = true,
    maxWidth = 520,
    mobileFullscreen = false,
    mobileTitle,
  } = props;
  const dialogRef = useDialogFocus(onClose);

  return (
    <div className={mobileFullscreen ? 'overlay overlay--mobile-full' : 'overlay'} role="dialog" aria-modal="true">
      <div
        ref={dialogRef}
        tabIndex={-1}
        className={mobileFullscreen ? 'modal modal--mobile-full' : 'modal'}
        style={{ maxWidth }}
      >
        {mobileFullscreen ? (
          <div className="mobile-modal-bar">
            <button type="button" className="mobile-modal-bar__back" onClick={onClose} aria-label={t('close')}>
              <span aria-hidden="true">←</span>
              <span>{mobileTitle ?? title}</span>
            </button>
            <IconButton ariaLabel={t('close')} onClick={onClose}>
              <IconX size={18} />
            </IconButton>
          </div>
        ) : null}
        <div className={mobileFullscreen ? 'modal__head modal__head--desktop-only' : 'modal__head'}>
          <div className="row" style={{ gap: 10 }}>
            {titleIsHeading ? <h2 className="h2">{title}</h2> : <h3 className="h3">{title}</h3>}
            {badge}
          </div>
          <IconButton ariaLabel={t('close')} onClick={onClose}>
            <IconX size={18} />
          </IconButton>
        </div>
        {subtitle !== undefined ? <p className="modal__sub">{subtitle}</p> : null}
        {children}
        {footer !== undefined ? <div className="modal__actions">{footer}</div> : null}
      </div>
    </div>
  );
}

interface ConfirmDialogProps {
  title: string;
  message: string;
  confirmLabel: string;
  onConfirm: () => void;
  onClose: () => void;
  subjectCard?: ReactNode;
  confirmIcon?: ReactNode;
  showDangerBadge?: boolean;
}

export function ConfirmDialog(props: ConfirmDialogProps): ReactElement {
  const {
    title,
    message,
    confirmLabel,
    onConfirm,
    onClose,
    subjectCard,
    confirmIcon,
    showDangerBadge = true,
  } = props;
  const dialogRef = useDialogFocus(onClose);

  return (
    <div className="overlay" role="dialog" aria-modal="true">
      <div
        ref={dialogRef}
        tabIndex={-1}
        className="modal modal--confirm"
        style={{ maxWidth: subjectCard !== undefined ? 560 : 480 }}
      >
        {showDangerBadge && subjectCard === undefined ? (
          <span className="danger-icon">
            <IconTrash size={22} />
          </span>
        ) : null}
        {subjectCard !== undefined ? (
          <div className="modal__head">
            <h2 className="h2">{title}</h2>
            <IconButton ariaLabel={t('close')} onClick={onClose}>
              <IconX size={18} />
            </IconButton>
          </div>
        ) : (
          <h2 className="h2">{title}</h2>
        )}
        {subjectCard}
        <p className="modal__sub" style={{ fontSize: 14, lineHeight: '20px' }}>
          {message}
        </p>
        <div
          className={
            subjectCard !== undefined
              ? 'modal__actions modal__actions--confirm-split'
              : 'modal__actions modal__actions--end modal__actions--confirm-stack'
          }
        >
          <Button variant={subjectCard !== undefined ? 'ghost' : 'outline'} onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button variant="danger" onClick={onConfirm}>
            {confirmIcon ?? <IconTrash size={16} />}
            <span>{confirmLabel}</span>
          </Button>
        </div>
      </div>
    </div>
  );
}

export type ToastKind = 'success' | 'warning' | 'error' | 'info';

interface ToastItem {
  id: number;
  kind: ToastKind;
  message: string;
}

let toastItems: ToastItem[] = [];
let toastCounter = 1;
const toastListeners = new Set<(items: ToastItem[]) => void>();

function emitToasts(): void {
  for (const listener of toastListeners) {
    listener(toastItems);
  }
}

export function notify(kind: ToastKind, message: string): void {
  const id = toastCounter++;
  toastItems = [...toastItems, { id, kind, message }];
  emitToasts();
  window.setTimeout(() => {
    toastItems = toastItems.filter((item) => item.id !== id);
    emitToasts();
  }, 4000);
}

function dismissToast(id: number): void {
  toastItems = toastItems.filter((item) => item.id !== id);
  emitToasts();
}

export function Toasts(): ReactElement {
  const [items, setItems] = useState<ToastItem[]>(toastItems);
  useEffect(() => {
    toastListeners.add(setItems);
    return () => {
      toastListeners.delete(setItems);
    };
  }, []);
  return (
    <div className="toasts" aria-live="polite">
      {items.map((item) => (
        <div key={item.id} className={`toast toast--${item.kind}`} role="status">
          <span className={`toast__icon toast__icon--${item.kind}`}>
            {item.kind === 'success' ? (
              <IconCheckCircle size={16} />
            ) : item.kind === 'warning' ? (
              <IconAlertTriangle size={16} />
            ) : item.kind === 'error' ? (
              <IconX size={16} />
            ) : (
              <IconInfo size={16} />
            )}
          </span>
          <span className="toast__text">{item.message}</span>
          <button
            type="button"
            className="toast__close"
            aria-label={t('close')}
            onClick={() => dismissToast(item.id)}
          >
            <IconX size={14} />
          </button>
        </div>
      ))}
    </div>
  );
}

export interface UiError {
  message: string;
  code?: string;
  requestId?: string;
  status?: number;
  fields?: { field: string; message: string }[];
  retryAfterSeconds?: number;
}

export function ErrorDialog(props: { error: UiError | null; onClose: () => void }): ReactElement | null {
  const { error, onClose } = props;
  const dialogRef = useDialogFocus(onClose, error !== null);
  if (error === null) {
    return null;
  }
  const fields = error.fields ?? [];
  const hasFields = fields.length > 0;
  const showRetryHint = !hasFields && (error.status === undefined || error.status >= 500);
  return (
    <div className="overlay" role="dialog" aria-modal="true">
      <div ref={dialogRef} tabIndex={-1} className="modal" style={{ maxWidth: 480 }}>
        <div className="modal__head">
          <h2 className="h2">{hasFields ? t('validationTitle') : t('errorTitle')}</h2>
          <IconButton ariaLabel={t('close')} onClick={onClose}>
            <IconX size={18} />
          </IconButton>
        </div>
        {hasFields ? (
          <ul className="stack stack--sm" style={{ margin: 0, paddingLeft: 18 }}>
            {fields.map((item) => (
              <li key={item.field}>{item.message}</li>
            ))}
          </ul>
        ) : (
          <p className="modal__sub">{error.message}</p>
        )}
        {showRetryHint ? <p className="field__hint">{t('retryHint')}</p> : null}
        {error.requestId !== undefined ? (
          <p className="field__hint">
            {t('requestIdLabel')}: {error.requestId}
          </p>
        ) : null}
        <div className="modal__actions modal__actions--end">
          <Button variant="outline" onClick={onClose}>
            {t('cancel')}
          </Button>
        </div>
      </div>
    </div>
  );
}

export function toUiError(error: unknown): UiError {
  if (error instanceof Error) {
    const withDetails = error as Error & {
      code?: string;
      requestId?: string;
      status?: number;
      fields?: { field: string; message: string }[];
      retryAfterSeconds?: number;
    };
    return {
      message: error.message,
      code: withDetails.code,
      requestId: withDetails.requestId,
      status: withDetails.status,
      fields: withDetails.fields,
      retryAfterSeconds: withDetails.retryAfterSeconds,
    };
  }
  return { message: t('offlineHint') };
}
