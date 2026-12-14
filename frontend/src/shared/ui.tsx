import { useEffect, useState } from 'react';
import type { ReactElement, ReactNode } from 'react';
import { t } from './i18n';
import { IconTrash, IconX } from './icons';

export function Spinner(): ReactElement {
  return <span className="spinner" role="status" aria-label={t('loading')} />;
}

/* ==========================================================================
   Кнопки
   ========================================================================== */

interface ButtonProps {
  children: ReactNode;
  onClick?: () => void;
  type?: 'button' | 'submit';
  variant?: 'primary' | 'outline' | 'ghost' | 'danger';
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
    disabled = false,
    loading = false,
    block = false,
    ariaLabel,
  } = props;
  const className = `btn btn--${variant}${block ? ' btn--block' : ''}`;
  return (
    <button
      type={type}
      className={className}
      onClick={onClick}
      disabled={disabled || loading}
      aria-label={ariaLabel}
    >
      {loading ? <Spinner /> : null}
      <span>{children}</span>
    </button>
  );
}

interface IconButtonProps {
  children: ReactNode;
  onClick?: () => void;
  ariaLabel: string;
  disabled?: boolean;
  small?: boolean;
  type?: 'button' | 'submit';
}

export function IconButton(props: IconButtonProps): ReactElement {
  const { children, onClick, ariaLabel, disabled = false, small = false, type = 'button' } = props;
  return (
    <button
      type={type}
      className={small ? 'iconbtn iconbtn--xs' : 'iconbtn'}
      onClick={onClick}
      disabled={disabled}
      aria-label={ariaLabel}
    >
      {children}
    </button>
  );
}

/* ==========================================================================
   Поля ввода
   ========================================================================== */

interface TextFieldProps {
  label?: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  placeholder?: string;
  icon?: ReactNode;
  action?: ReactNode;
  required?: boolean;
  hint?: string;
  error?: string;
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
    hint,
    error,
    autoComplete,
    inputMode,
    onBlur,
  } = props;
  return (
    <label className="field">
      {label !== undefined ? <span className="field__label">{label}</span> : null}
      <span className="input">
        {icon !== undefined ? <span className="input__icon">{icon}</span> : null}
        <input
          type={type}
          value={value}
          placeholder={placeholder}
          required={required}
          autoComplete={autoComplete}
          inputMode={inputMode}
          onChange={(event) => onChange(event.target.value)}
          onBlur={onBlur}
        />
        {action !== undefined ? <span className="input__action">{action}</span> : null}
      </span>
      {error !== undefined ? <span className="field__error">{error}</span> : null}
      {error === undefined && hint !== undefined ? <span className="field__hint">{hint}</span> : null}
    </label>
  );
}

/* ==========================================================================
   Бейджи и аватары
   ========================================================================== */

type BadgeTone = 'pine' | 'sand' | 'amber' | 'clay' | 'moss';

export function Badge(props: { children: ReactNode; tone?: BadgeTone }): ReactElement {
  const { children, tone = 'pine' } = props;
  return <span className={`badge badge--${tone}`}>{children}</span>;
}

export function Avatar(props: { name: string; owner?: boolean }): ReactElement {
  const { name, owner = false } = props;
  const letter = name.trim().charAt(0).toUpperCase() || '?';
  return <span className={owner ? 'avatar avatar--owner' : 'avatar'}>{letter}</span>;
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

/* ==========================================================================
   Модальные окна и диалоги
   ========================================================================== */

interface ModalProps {
  title: string;
  subtitle?: string;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
  titleIsHeading?: boolean;
}

export function Modal(props: ModalProps): ReactElement {
  const { title, subtitle, onClose, children, footer, titleIsHeading = true } = props;
  return (
    <div className="overlay" role="dialog" aria-modal="true">
      <div className="modal">
        <div className="modal__head">
          {titleIsHeading ? <h2 className="h2">{title}</h2> : <h3 className="h3">{title}</h3>}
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
}

/** Диалог необратимого удаления (Э-9 9а). */
export function ConfirmDialog(props: ConfirmDialogProps): ReactElement {
  const { title, message, confirmLabel, onConfirm, onClose } = props;
  return (
    <div className="overlay" role="dialog" aria-modal="true">
      <div className="modal" style={{ maxWidth: 480 }}>
        <span className="danger-icon">
          <IconTrash size={22} />
        </span>
        <h2 className="h2">{title}</h2>
        <p className="modal__sub">{message}</p>
        <div className="modal__actions modal__actions--end">
          <Button variant="outline" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button variant="danger" onClick={onConfirm}>
            <IconTrash size={16} />
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}

/* ==========================================================================
   Тосты (Э-9 9б)
   ========================================================================== */

export type ToastKind = 'success' | 'error' | 'info';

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
          {item.message}
        </div>
      ))}
    </div>
  );
}

/* ==========================================================================
   Ошибки
   ========================================================================== */

export interface UiError {
  message: string;
  code?: string;
  requestId?: string;
  status?: number;
  fields?: { field: string; message: string }[];
}

export function ErrorDialog(props: { error: UiError | null; onClose: () => void }): ReactElement | null {
  const { error, onClose } = props;
  if (error === null) {
    return null;
  }
  const fields = error.fields ?? [];
  const hasFields = fields.length > 0;
  const showRetryHint = !hasFields && (error.status === undefined || error.status >= 500);
  return (
    <div className="overlay" role="dialog" aria-modal="true">
      <div className="modal" style={{ maxWidth: 480 }}>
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
          <p className="field__hint">ID запроса: {error.requestId}</p>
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
    };
    return {
      message: error.message,
      code: withDetails.code,
      requestId: withDetails.requestId,
      status: withDetails.status,
      fields: withDetails.fields,
    };
  }
  return { message: t('offlineHint') };
}
