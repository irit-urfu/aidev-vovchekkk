import React from 'react';
import { createRoot } from 'react-dom/client';
import 'maplibre-gl/dist/maplibre-gl.css';
import './shared/styles.css';
import { t } from './shared/i18n';
import { App } from './App';

const container = document.getElementById('root');
if (container === null) {
  throw new Error(t('rootNotFound'));
}

createRoot(container).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
