import { useEffect, useRef } from "react";
import { Box, Container, Typography, SvgIcon } from "@mui/material";

/* ---------- Brand tokens (same as the Agents section) ---------- */
const C = {
  base: "#10081C",
  text: "#F7F2FF",
  muted: "#C4B8D9",
  accent: "#B887FF",
  cite: "#5EF2D6",
  line: "rgba(196,184,217,0.2)",
  surface: "#170D26",
};
const DISPLAY = "'Sora', sans-serif";
const BODY = "'Instrument Sans', sans-serif";

const CARD_BG = "rgba(23,13,38,0.55)";
const CARD_BORDER = "rgba(196,184,217,0.16)";

/* ---------- Inline line icons (no @mui/icons-material needed) ---------- */
function LineIcon({ children, ...props }) {
  return (
    <SvgIcon
      {...props}
      viewBox="0 0 24 24"
      sx={{
        fill: "none",
        stroke: "currentColor",
        strokeWidth: 1.5,
        strokeLinecap: "round",
        strokeLinejoin: "round",
        ...props.sx,
      }}
    >
      {children}
    </SvgIcon>
  );
}

const RocketIcon = (p) => (
  <LineIcon {...p}>
    <path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z" />
    <path d="m12 15-3-3a22 22 0 0 1 2-5.2 9 9 0 0 1 3.4 2.99" />
    <path d="M15 12h-3.437" />
    <path d="M12 15v-3.437" />
    <path d="M15 12a15.91 15.91 0 0 1 8.71 6.71c.32.74-.29 1.54-1.07 1.28A15.86 15.86 0 0 0 15 12Z" />
  </LineIcon>
);

const UsersIcon = (p) => (
  <LineIcon {...p}>
    <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
    <circle cx="9" cy="7" r="4" />
    <path d="M22 21v-2a4 4 0 0 0-3-3.87" />
    <path d="M16 3.13a4 4 0 0 1 0 7.75" />
  </LineIcon>
);

const BriefcaseIcon = (p) => (
  <LineIcon {...p}>
    <rect x="2" y="7" width="20" height="14" rx="2" />
    <path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16" />
  </LineIcon>
);

/* ---------- Content ---------- */
const AUDIENCES = [
  {
    title: "Founders and small businesses",
    text: "See whether AI answers mention you, and what to work on first.",
    Icon: RocketIcon,
    color: C.accent,
  },
  {
    title: "Marketing teams",
    text: "Find unclear content and gaps your competitors already cover.",
    Icon: UsersIcon,
    color: C.cite,
  },
  {
    title: "SEO agencies and consultants",
    text: "Add AI visibility findings to the search work you do for clients.",
    Icon: BriefcaseIcon,
    color: "#8FA8FF",
  },
];

/* ---------- Section ---------- */
export default function WhoItsFor() {
  const sectionRef = useRef(null);
  const canvasRef = useRef(null);
  const glowRef = useRef(null);
  const headerRef = useRef(null);
  const cardRefs = useRef([]);

  useEffect(() => {
    const section = sectionRef.current;
    const canvas = canvasRef.current;
    const glow = glowRef.current;
    const header = headerRef.current;
    if (!section || !canvas || !glow || !header) return;

    const ctx = canvas.getContext("2d");
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const canHover = window.matchMedia("(hover: hover)").matches;

    let w = 0;
    let h = 0;
    let mouseX = 0;
    let mouseY = 0;
    let targetX = 0;
    let targetY = 0;
    let moving = false;
    let raf = 0;

    const resize = () => {
      const dpr = window.devicePixelRatio || 1;
      w = section.clientWidth;
      h = section.clientHeight;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(section);

    const onMove = (e) => {
      const r = section.getBoundingClientRect();
      targetX = e.clientX - r.left;
      targetY = e.clientY - r.top;
      if (!moving) {
        moving = true;
        mouseX = targetX;
        mouseY = targetY;
        glow.style.opacity = "1";
      }
    };
    const onLeave = () => {
      moving = false;
      glow.style.opacity = "0";
    };
    if (canHover && !reduceMotion) {
      section.addEventListener("pointermove", onMove);
      section.addEventListener("pointerleave", onLeave);
    }

    const particles = Array.from({ length: 50 }, () => ({
      x: Math.random() * (w || 1200),
      y: Math.random() * (h || 700),
      vx: (Math.random() - 0.5) * 0.3,
      vy: (Math.random() - 0.5) * 0.3,
      size: Math.random() * 1.5 + 0.5,
    }));

    const cards = cardRefs.current.filter(Boolean).map((el) => ({ el, x: 0, y: 0, s: 1 }));
    const headerState = { x: 0, y: 0 };

    function draw() {
      mouseX += (targetX - mouseX) * 0.1;
      mouseY += (targetY - mouseY) * 0.1;
      const sr = section.getBoundingClientRect();
      const active = moving && !reduceMotion;

      glow.style.transform = `translate3d(${mouseX}px, ${mouseY}px, 0) translate(-50%, -50%)`;
      ctx.clearRect(0, 0, w, h);

      /* Field lines */
      const spacing = 40;
      ctx.lineWidth = 1;
      for (let x = 0; x < w; x += spacing) {
        for (let y = 0; y < h; y += spacing) {
          const dx = mouseX - x;
          const dy = mouseY - y;
          const dist = Math.sqrt(dx * dx + dy * dy);
          let angle = Math.PI / 4;
          let len = 3;
          let alpha = 0.05;
          if (dist < 350 && active) {
            angle = Math.atan2(dy, dx) + Math.PI / 2;
            const force = Math.pow((350 - dist) / 350, 1.5);
            len += force * 10;
            alpha += force * 0.35;
            ctx.strokeStyle = `rgba(184,135,255,${alpha})`;
          } else {
            ctx.strokeStyle = `rgba(196,184,217,${alpha})`;
          }
          ctx.beginPath();
          ctx.moveTo(x - Math.cos(angle) * len, y - Math.sin(angle) * len);
          ctx.lineTo(x + Math.cos(angle) * len, y + Math.sin(angle) * len);
          ctx.stroke();
        }
      }

      /* Particles */
      particles.forEach((p) => {
        if (!reduceMotion) {
          p.x = (p.x + p.vx + w) % w;
          p.y = (p.y + p.vy + h) % h;
        }
        const dx = mouseX - p.x;
        const dy = mouseY - p.y;
        const dist = Math.sqrt(dx * dx + dy * dy) || 1;
        let s = p.size;
        let a = 0.18;
        let col = "196,184,217";
        if (dist < 200 && active) {
          const f = (200 - dist) / 200;
          p.x -= (dx / dist) * f * 2;
          p.y -= (dy / dist) * f * 2;
          s += f * 2;
          a += f * 0.5;
          col = "94,242,214";
        }
        ctx.fillStyle = `rgba(${col},${a})`;
        ctx.beginPath();
        ctx.arc(p.x, p.y, s, 0, Math.PI * 2);
        ctx.fill();
      });

      /* Cards: repelled by the cursor */
      cards.forEach((c) => {
        const r = c.el.getBoundingClientRect();
        const cx = r.left - sr.left + r.width / 2;
        const cy = r.top - sr.top + r.height / 2;
        const dx = mouseX - cx;
        const dy = mouseY - cy;
        const dist = Math.sqrt(dx * dx + dy * dy) || 1;
        let tx = 0;
        let ty = 0;
        let ts = 1;
        if (dist < 400 && active) {
          const f = Math.pow((400 - dist) / 400, 2);
          tx = -(dx / dist) * f * 25;
          ty = -(dy / dist) * f * 25;
          ts = 1 + f * 0.03;
          c.el.style.background = `radial-gradient(circle at ${targetX - (r.left - sr.left)}px ${
            targetY - (r.top - sr.top)
          }px, rgba(184,135,255,0.16), transparent 70%), ${CARD_BG}`;
          c.el.style.borderColor = `rgba(184,135,255,${0.16 + f * 0.35})`;
        } else {
          c.el.style.background = CARD_BG;
          c.el.style.borderColor = CARD_BORDER;
        }
        c.x += (tx - c.x) * 0.1;
        c.y += (ty - c.y) * 0.1;
        c.s += (ts - c.s) * 0.1;
        c.el.style.transform = `translate3d(${c.x}px, ${c.y}px, 0) scale(${c.s})`;
      });

      /* Header: gentle push */
      {
        const r = header.getBoundingClientRect();
        const cx = r.left - sr.left + r.width / 2;
        const cy = r.top - sr.top + r.height / 2;
        const dx = mouseX - cx;
        const dy = mouseY - cy;
        const dist = Math.sqrt(dx * dx + dy * dy) || 1;
        let tx = 0;
        let ty = 0;
        if (dist < 500 && active) {
          const f = Math.pow((500 - dist) / 500, 2);
          tx = -(dx / dist) * f * 25;
          ty = -(dy / dist) * f * 25;
        }
        headerState.x += (tx - headerState.x) * 0.1;
        headerState.y += (ty - headerState.y) * 0.1;
        header.style.transform = `translate3d(${headerState.x}px, ${headerState.y}px, 0)`;
      }

      if (!reduceMotion) raf = requestAnimationFrame(draw);
    }
    draw();

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      section.removeEventListener("pointermove", onMove);
      section.removeEventListener("pointerleave", onLeave);
    };
  }, []);

  return (
    <Box
      ref={sectionRef}
      component="section"
      id="who-its-for"
      sx={{
        position: "relative",
        bgcolor: C.base,
        color: C.text,
        py: { xs: 9, md: 14 },
        overflow: "hidden",
        "&::selection, & *::selection": { bgcolor: "rgba(184,135,255,0.35)" },
      }}
    >
      {/* Field + particles */}
      <Box
        ref={canvasRef}
        component="canvas"
        aria-hidden="true"
        sx={{ position: "absolute", top: 0, left: 0, pointerEvents: "none", zIndex: 0 }}
      />
      {/* Cursor glow */}
      <Box
        ref={glowRef}
        aria-hidden="true"
        sx={{
          position: "absolute",
          top: 0,
          left: 0,
          width: 480,
          height: 480,
          borderRadius: "50%",
          bgcolor: "rgba(184,135,255,0.12)",
          filter: "blur(80px)",
          pointerEvents: "none",
          zIndex: 0,
          opacity: 0,
          transition: "opacity .5s",
          mixBlendMode: "screen",
          transform: "translate(-50%, -50%)",
        }}
      />

      <Container maxWidth="lg" sx={{ position: "relative", zIndex: 1 }}>
        {/* Header */}
        <Box ref={headerRef} sx={{ textAlign: "center", maxWidth: 760, mx: "auto", mb: { xs: 7, md: 10 } }}>
          <Box
            sx={{
              display: "inline-flex",
              alignItems: "center",
              gap: 1,
              px: 1.75,
              py: 0.5,
              mb: 3,
              borderRadius: 99,
              bgcolor: "rgba(184,135,255,0.1)",
              border: "1px solid rgba(184,135,255,0.28)",
              color: C.accent,
              fontFamily: BODY,
              fontSize: 13,
              fontWeight: 500,
            }}
          >
            <Box sx={{ width: 6, height: 6, borderRadius: "50%", bgcolor: C.accent }} />
            Built for the people who own search
          </Box>

          <Typography
            component="h2"
            sx={{
              fontFamily: DISPLAY,
              fontWeight: 600,
              fontSize: { xs: "2rem", md: "3.25rem" },
              letterSpacing: "-0.03em",
              lineHeight: 1.15,
              mb: 3,
              background: `linear-gradient(180deg, ${C.text} 30%, ${C.muted})`,
              WebkitBackgroundClip: "text",
              backgroundClip: "text",
              WebkitTextFillColor: "transparent",
            }}
          >
            Who it’s for
          </Typography>

          <Typography
            sx={{
              fontFamily: BODY,
              fontSize: { xs: 17, md: 20 },
              lineHeight: 1.6,
              color: C.muted,
              maxWidth: 560,
              mx: "auto",
            }}
          >
            Whether you run the business, the content or the client work, you get a clear view of how AI
            sees your brand.
          </Typography>
        </Box>

        {/* Cards */}
        <Box
          sx={{
            display: "grid",
            gridTemplateColumns: { xs: "1fr", md: "repeat(3, 1fr)" },
            gap: 3,
          }}
        >
          {AUDIENCES.map(({ title, text, Icon, color }, i) => (
            <Box
              key={title}
              ref={(el) => (cardRefs.current[i] = el)}
              sx={{
                position: "relative",
                display: "flex",
                flexDirection: "column",
                gap: 2,
                p: { xs: 3.5, md: 4 },
                borderRadius: 5,
                border: `1px solid ${CARD_BORDER}`,
                bgcolor: CARD_BG,
                backdropFilter: "blur(16px)",
                willChange: "transform",
              }}
            >
              <Box
                sx={{
                  width: 48,
                  height: 48,
                  borderRadius: 3,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  bgcolor: `${color}1a`,
                  border: `1px solid ${color}40`,
                  color,
                  boxShadow: `0 0 24px ${color}26`,
                }}
              >
                <Icon sx={{ fontSize: 26 }} />
              </Box>
              <Box sx={{ mt: 1 }}>
                <Typography
                  component="h3"
                  sx={{ fontFamily: DISPLAY, fontWeight: 500, fontSize: 21, lineHeight: 1.3, color: C.text, mb: 1.25 }}
                >
                  {title}
                </Typography>
                <Typography sx={{ fontFamily: BODY, fontSize: 16, lineHeight: 1.65, color: C.muted }}>
                  {text}
                </Typography>
              </Box>
            </Box>
          ))}
        </Box>
      </Container>
    </Box>
  );
}