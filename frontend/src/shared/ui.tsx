import type { ReactElement, ReactNode } from 'react';
import { t } from './i18n';

export function Spinner(): ReactElement {
  return <span className="spinner" role="status" aria-label={t('loading')} />;
}

interface ButtonProps {
  children: ReactNode;
  onClick?: () => void;
  type?: 'button' | 'submit';
  variant?: 'primary' | 'ghost' | 'danger';
  disabled?: boolean;
  loading?: boolean;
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
    ariaLabel,
  } = props;
  return (
    <button
      type={type}
      className={`btn btn-${variant}`}
      onClick={onClick}
      disabled={disabled || loading}
      aria-label={ariaLabel}
    >
      {loading ? <Spinner /> : null}
      <span>{children}</span>
    </button>
  );
}

interface FieldProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  placeholder?: string;
  required?: boolean;
}

export function Field(props: FieldProps): ReactElement {
  const { label, value, onChange, type = 'text', placeholder, required = false } = props;
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <input
        className="field-input"
        type={type}
        value={value}
        placeholder={placeholder}
        required={required}
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  );
}

export interface UiError {
  message: string;
  code?: string;
  requestId?: string;
  fields?: { field: string; message: string }[];
}

export function ErrorDialog(props: { error: UiError | null; onClose: () => void }): ReactElement | null {
  const { error, onClose } = props;
  if (error === null) {
    return null;
  }
  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <div className="modal">
        <h3>{t('errorTitle')}</h3>
        <p className="error-cause">{error.message}</p>
        {error.fields !== undefined && error.fields.length > 0 ? (
          <ul className="error-fields">
            {error.fields.map((item) => (
              <li key={item.field}>{item.message}</li>
            ))}
          </ul>
        ) : null}
        <p className="error-action">{t('retryHint')}</p>
        {error.requestId !== undefined ? (
          <p className="error-request-id">ID запроса: {error.requestId}</p>
        ) : null}
        <div className="modal-actions">
          <Button variant="ghost" onClick={onClose}>
            {t('cancel')}
          </Button>
        </div>
      </div>
    </div>
  );
}

export function toUiError(error: unknown): UiError {
  if (error instanceof Error) {
    const withCode = error as Error & {
      code?: string;
      requestId?: string;
      fields?: { field: string; message: string }[];
    };
    return {
      message: error.message,
      code: withCode.code,
      requestId: withCode.requestId,
      fields: withCode.fields,
    };
  }
  return { message: t('offlineHint') };
}
