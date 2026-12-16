import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App.jsx';
import './styles.css';
import './studio-v2.css';
import './studio-burgundy.css';
import './integrity-lab.css';
import './claim-challenge.css';
import './benchmark.css';

createRoot(document.getElementById('root')).render(
  <React.StrictMode><App /></React.StrictMode>,
);
