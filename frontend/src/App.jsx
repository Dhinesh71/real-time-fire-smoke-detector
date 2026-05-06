import React, { useState, useEffect, useRef } from 'react';
import { io } from 'socket.io-client';
import axios from 'axios';
import { Bell, Flame, Activity, ShieldCheck, AlertTriangle, Volume2 } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

const isLocalHost = ['localhost', '127.0.0.1'].includes(window.location.hostname);
const BACKEND_URL = import.meta.env.VITE_BACKEND_URL ||
  (isLocalHost ? 'http://localhost:5000' : window.location.origin);

export default function App() {
  const [alerts, setAlerts] = useState([]);
  const [systemStatus, setSystemStatus] = useState('MONITORING');
  const [audioUnlocked, setAudioUnlocked] = useState(false);
  const socketRef   = useRef(null);
  const audioCtxRef = useRef(null);   // Web Audio API context
  const audioBuffRef= useRef(null);   // decoded PCM buffer of alert_sound.mp3

  // ── Unlock + load audio on first user gesture anywhere on page ──────────
  useEffect(() => {
    const unlock = async () => {
      if (audioUnlocked) return;
      try {
        const ctx = new (window.AudioContext || window.webkitAudioContext)();
        if (ctx.state === 'suspended') await ctx.resume();
        audioCtxRef.current = ctx;

        // Fetch and decode the mp3 into a reusable PCM buffer
        const res  = await fetch('/assets/alert_sound.mp3');
        const buf  = await res.arrayBuffer();
        audioBuffRef.current = await ctx.decodeAudioData(buf);

        setAudioUnlocked(true);
        console.log('[Audio] Context unlocked and buffer ready.');
      } catch (e) {
        console.error('[Audio] Unlock failed:', e);
      }
    };

    window.addEventListener('click', unlock, { once: true });
    return () => window.removeEventListener('click', unlock);
  }, [audioUnlocked]);

  // ── Helper: play the decoded buffer instantly ────────────────────────────
  const playAlarm = () => {
    const ctx = audioCtxRef.current;
    const buf = audioBuffRef.current;
    if (!ctx || !buf) { console.warn('[Audio] Not ready yet.'); return; }
    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.connect(ctx.destination);
    src.start(0);
  };

  useEffect(() => {
    // Fetch initial history
    axios.get(`${BACKEND_URL}/alerts`)
      .then(res => setAlerts(res.data))
      .catch(err => console.error(err));

    // Connect to WebSocket
    socketRef.current = io(BACKEND_URL);
    socketRef.current.on('new_alert', (alert) => {
      setAlerts(prev => [alert, ...prev]);
      setSystemStatus('ALERT');
      playAlarm();   // uses Web Audio — no autoplay block
      setTimeout(() => setSystemStatus('MONITORING'), 5000);
    });

    return () => socketRef.current.disconnect();
  }, []);   // eslint-disable-line react-hooks/exhaustive-deps

  const totalAlerts = alerts.length;

  return (
    <div className="dashboard">
      {/* ── Header ── */}
      <header className="header">
        <div className="header-brand">
          <div className="brand-icon">
            <Flame color="#fff" size={22} />
          </div>
          <div>
            <h1 className="brand-title">Fire Defense Hub</h1>
            <p className="brand-sub">Live Edge AI Surveillance Subsystem</p>
          </div>
        </div>

        <div className={`system-badge ${systemStatus === 'ALERT' ? 'badge-alert' : 'badge-ok'}`}>
          {systemStatus === 'ALERT'
            ? <><AlertTriangle size={14} /> ALERT TRIGGERED</>
            : <><Activity size={14} /> MONITORING</>}
        </div>
      </header>

      {/* ── Stat Row ── */}
      <div className="stat-row">
        <StatCard title="Total Detections" value={totalAlerts} icon={<Bell size={18} color="#ff3d00" />} />
        <StatCard title="Alarm"            value="ALWAYS ON"   icon={<ShieldCheck size={18} color="#00e676" />} accent />
      </div>

      {/* ── Detection Timeline ── */}
      <section className="timeline-section">
        <div className="timeline-header">
          <Bell size={20} color="#ff3d00" />
          <span>DETECTION TIMELINE</span>
          <span className="timeline-count">{totalAlerts} EVENTS</span>
        </div>

        <div className="alert-list">
          <AnimatePresence>
            {alerts.map((alert, idx) => (
              <motion.div
                key={alert.id ?? idx}
                initial={{ opacity: 0, y: -20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, x: 40 }}
                transition={{ duration: 0.3 }}
                className="alert-item"
              >
                {alert.image_url && (
                  <img src={alert.image_url} className="alert-image" alt="Detection snapshot" />
                )}
                <div className="alert-details">
                  <div className="alert-type">
                    {alert.label ? alert.label.toUpperCase() : 'FIRE / SMOKE CONFIRMED'}
                  </div>
                  <div className="alert-time">{alert.timestamp}</div>
                  {alert.confidence != null && (
                    <div className="alert-confidence">
                      Confidence: {(alert.confidence * 100).toFixed(1)}%
                      <div className="confidence-bar">
                        <div
                          className="confidence-fill"
                          style={{ width: `${(alert.confidence * 100).toFixed(1)}%` }}
                        />
                      </div>
                    </div>
                  )}
                </div>
              </motion.div>
            ))}
          </AnimatePresence>

          {alerts.length === 0 && (
            <div className="empty-state">
              <Bell size={48} className="empty-icon" />
              <p>No incidents logged.</p>
              <span>System is actively monitoring…</span>
            </div>
          )}
        </div>
      </section>

      {/* One-time audio unlock banner */}
      {!audioUnlocked && (
        <div style={{
          position: 'fixed', bottom: '20px', left: '50%', transform: 'translateX(-50%)',
          background: '#1a1a1a', border: '1px solid #ff3d00', borderRadius: '10px',
          padding: '10px 22px', display: 'flex', alignItems: 'center', gap: '10px',
          fontSize: '0.8rem', color: '#ff3d00', fontWeight: 700, zIndex: 999,
          boxShadow: '0 0 20px rgba(255,61,0,0.3)', cursor: 'pointer',
          animation: 'pulse-badge 1s infinite alternate',
        }}>
          <Volume2 size={16} /> Click anywhere to enable alarm audio
        </div>
      )}
    </div>
  );
}

function StatCard({ title, value, icon, accent }) {
  return (
    <div className={`stat-card ${accent ? 'stat-card-accent' : ''}`}>
      <div className="stat-icon">{icon}</div>
      <div>
        <div className="stat-label">{title}</div>
        <div className="stat-value">{value}</div>
      </div>
    </div>
  );
}
