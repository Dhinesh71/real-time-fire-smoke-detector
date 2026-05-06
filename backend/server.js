require('dotenv').config();
const express = require('express');
const cors    = require('cors');
const multer  = require('multer');
const http    = require('http');
const { Server } = require('socket.io');
const path    = require('path');
const fs      = require('fs');

// ── Config ────────────────────────────────────────────────────────────────────
const PORT      = process.env.PORT      || 5000;
const PUBLIC_HOST = process.env.PUBLIC_HOST || `http://localhost:${PORT}`;

// ── Express + Socket.io ───────────────────────────────────────────────────────
const app    = express();
const server = http.createServer(app);
const io     = new Server(server, {
  cors: { origin: '*', methods: ['GET', 'POST'] },
});

app.use(cors());
app.use(express.json());
app.use('/uploads', express.static(path.join(__dirname, 'uploads')));

// ── Serve Frontend (Monolith Mode) ───────────────────────────────────────────
const frontendDir = path.join(__dirname, '..', 'frontend', 'dist');
const hasFrontend = fs.existsSync(frontendDir);

if (hasFrontend) {
  console.log(`[Backend] Serving frontend from: ${frontendDir}`);
  app.use(express.static(frontendDir));
} else {
  console.warn(`[Backend] Frontend dist NOT found at: ${frontendDir}`);
}

// Ensure uploads folder exists
const uploadsDir = path.join(__dirname, 'uploads');
if (!fs.existsSync(uploadsDir)) fs.mkdirSync(uploadsDir, { recursive: true });

// ── Multer ────────────────────────────────────────────────────────────────────
const storage = multer.diskStorage({
  destination: (_req, _file, cb) => cb(null, uploadsDir),
  filename:    (_req,  file, cb) => cb(null, `${Date.now()}-${file.originalname}`),
});
const upload = multer({ storage, limits: { fileSize: 10 * 1024 * 1024 } }); // 10 MB max

// ── In-memory alert store (last 100) ─────────────────────────────────────────
let alerts = [];

// ── Routes ────────────────────────────────────────────────────────────────────

// Health-check
app.get('/health', (_req, res) => res.json({ status: 'ok', alerts: alerts.length }));

// Receive alert from Edge-AI
app.post('/alerts', upload.single('image'), (req, res) => {
  const { event_type, confidence, timestamp } = req.body;

  // Detect correct base URL for images
  const host = req.get('host');
  const protocol = req.headers['x-forwarded-proto'] || req.protocol;
  const currentHost = `${protocol}://${host}`;

  // Build a stable, env-configurable image URL (fallback to detected host)
  const image_url = req.file
    ? `${PUBLIC_HOST.includes('localhost') ? currentHost : PUBLIC_HOST}/uploads/${req.file.filename}`
    : null;

  const newAlert = {
    id:         Date.now(),
    event_type,
    label:      event_type,              // alias so frontend filter works
    confidence: parseFloat(confidence) || 0,
    timestamp,
    image_url,
  };

  alerts.unshift(newAlert);
  if (alerts.length > 100) alerts.pop();   // keep last 100

  io.emit('new_alert', newAlert);
  console.log(`[Alert] ${event_type} | conf=${confidence} | ${timestamp}`);

  res.status(200).json({ success: true, alert: newAlert });
});

// Serve alert history to frontend on load
app.get('/alerts', (_req, res) => res.json(alerts));

// Root route fallback / Frontend serving
if (hasFrontend) {
  app.use((req, res, next) => {
    // Only serve index.html if it's not an API or uploads request
    if (!req.path.startsWith('/alerts') && !req.path.startsWith('/uploads') && !req.path.startsWith('/health')) {
      const indexPath = path.join(frontendDir, 'index.html');
      if (fs.existsSync(indexPath)) {
        res.sendFile(indexPath);
      } else {
        res.status(404).json({ error: 'Frontend built but index.html missing' });
      }
    } else {
      next(); // let it fall through to 404
    }
  });
} else {
  // If NO frontend found, provide a status page on root so user doesn't see "Cannot GET /"
  app.get('/', (req, res) => {
    res.send(`
      <div style="font-family: sans-serif; padding: 40px; text-align: center;">
        <h1 style="color: #4f46e5;">Backend is Running!</h1>
        <p>The backend server is active at <b>${req.get('host')}</b>.</p>
        <p style="color: #6b7280;">Note: Frontend build (dist) was not found. If this is production, ensure you ran <code>npm run build</code> in the frontend folder.</p>
        <div style="margin-top: 20px;">
          <a href="/health" style="color: #2563eb; text-decoration: none; margin: 0 10px;">Check Health</a>
          <a href="/alerts" style="color: #2563eb; text-decoration: none; margin: 0 10px;">Check Alerts</a>
        </div>
      </div>
    `);
  });
}

// ── Start ─────────────────────────────────────────────────────────────────────
server.listen(PORT, () => {
  console.log(`[Backend] Listening on ${PUBLIC_HOST}`);
  console.log(`[Backend] Health: ${PUBLIC_HOST}/health`);
});
