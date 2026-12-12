import React from 'react';
import { createRoot } from 'react-dom/client';
import 'maplibre-gl/dist/maplibre-gl.css';
import './shared/styles.css';
import { App } from './App';

const container = document.getElementById('root');
if (container === null) {
  throw new Error('Корневой элемент приложения не найден');
}

createRoot(container).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
