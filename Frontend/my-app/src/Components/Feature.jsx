import { useState } from "react";
import { Box, Container, Typography, Button } from "@mui/material";
import { keyframes } from "@mui/material/styles";
import FindInPageIcon from "@mui/icons-material/FindInPage";
import SmartToyIcon from "@mui/icons-material/SmartToy";
import TrendingUpIcon from "@mui/icons-material/TrendingUp";
import BalanceIcon from "@mui/icons-material/Balance";
import CompareArrowsIcon from "@mui/icons-material/CompareArrows";
import TravelExploreIcon from "@mui/icons-material/TravelExplore";
import HubIcon from "@mui/icons-material/Hub";

/* ---------- Brand tokens ---------- */
const C = {
  base: "#10081C",
  text: "#F7F2FF",
  muted: "#C4B8D9",
  accent: "#B887FF",
  cite: "#5EF2D6",
  line: "rgba(196,184,217,0.2)",
  surface: "#170D26", // slightly lifted from base for node backgrounds
};
const DISPLAY = "'Sora', sans-serif";
const BODY = "'Instrument Sans', sans-serif";

/* ---------- Agents ---------- */
const AGENTS = [
  {
    name: "Website Audit Agent",
    api: "/api/audit",
    Icon: FindInPageIcon,
    color: "#B887FF",
    text: "Reviews your pages for technical and content problems that hold them back.",
    output: "Technical and content findings",
  },
  {
    name: "AI Readiness Agent",
    api: "/api/ai-readiness",
    Icon: SmartToyIcon,
    color: "#5EF2D6",
    text: "Checks whether AI crawlers can reach and read your site.",
    output: "Crawler accessibility and readiness report",
  },
  {
    name: "Visibility Agent",
    api: "/api/visibility",
    Icon: TrendingUpIcon,
    color: "#8FA8FF",
    text: "Looks at where you rank and how easily people can find you in search.",
    output: "Search ranking and visibility results",
  },
  {
    name: "AI Evaluation Agent",
    api: "/api/ai-judge",
    Icon: BalanceIcon,
    color: "#FFD27A",
    text: "Judges whether your content is clear and answers questions well.",
    output: "Content clarity and answer quality assessment",
  },
  {
    name: "Competitor Intelligence Agent",
    api: "/api/competitors",
    Icon: CompareArrowsIcon,
    color: "#FF9AD5",
    text: "Compares your content with your competitors’ to see where they lead.",
    output: "Competitor strengths and content gaps",
  },
  {
    name: "AI Search Agent",
    api: "/api/ai-answers",
    Icon: TravelExploreIcon,
    color: "#7CD7FF",
    text: "Examines AI-generated answers to see if and how your brand appears.",
    output: "Brand mentions, citations and AI answers",
  },
];

/* Hexagon layout: node i sits at -90° + i*60° around the centre */
const RADIUS = 38; // % of the container
const positions = AGENTS.map((_, i) => {
  const a = ((-90 + i * 60) * Math.PI) / 180;
  return { x: 50 + RADIUS * Math.cos(a), y: 50 + RADIUS * Math.sin(a) };
});

const spin = keyframes`from { transform: rotate(0deg); } to { transform: rotate(360deg); }`;
const pulse = keyframes`0%,100% { opacity: .35; } 50% { opacity: 1; }`;

/* ---------- Visual (left column) ---------- */
function NetworkVisual({ active, setActive }) {
  const size = 600;
  const c = size / 2;
  const r = (RADIUS / 100) * size;
  const pts = positions.map((p) => ({ x: (p.x / 100) * size, y: (p.y / 100) * size }));

  return (
    <Box
      sx={{
        position: "relative",
        width: "100%",
        maxWidth: 560,
        aspectRatio: "1 / 1",
        mx: "auto",
      }}
    >
      {/* Background glow */}
      <Box
        sx={{
          position: "absolute",
          inset: 0,
          borderRadius: "50%",
          background: `radial-gradient(circle at 30% 25%, rgba(184,135,255,0.18), transparent 60%),
                       radial-gradient(circle at 75% 80%, rgba(94,242,214,0.10), transparent 60%)`,
          filter: "blur(30px)",
        }}
      />

      {/* Connecting lines */}
      <Box
        component="svg"
        viewBox={`0 0 ${size} ${size}`}
        aria-hidden="true"
        sx={{ position: "absolute", inset: 0, width: "100%", height: "100%", pointerEvents: "none" }}
      >
        {/* Ring between agents */}
        <polygon
          points={pts.map((p) => `${p.x},${p.y}`).join(" ")}
          fill="none"
          stroke={C.line}
          strokeWidth="1"
          strokeDasharray="4 6"
        />
        {/* Spokes to the centre */}
        {pts.map((p, i) => (
          <line
            key={AGENTS[i].api}
            x1={c}
            y1={c}
            x2={p.x}
            y2={p.y}
            stroke={active === i ? AGENTS[i].color : C.line}
            strokeWidth={active === i ? 1.5 : 1}
            strokeDasharray="8 8"
            style={{ transition: "stroke .25s, stroke-width .25s" }}
          />
        ))}
        <circle cx={c} cy={c} r={r} fill="none" stroke="rgba(196,184,217,0.06)" />
      </Box>

      {/* Centre node */}
      <Box
        sx={{
          position: "absolute",
          top: "50%",
          left: "50%",
          transform: "translate(-50%, -50%)",
          width: { xs: 104, md: 128 },
          height: { xs: 104, md: 128 },
          borderRadius: "50%",
          bgcolor: C.surface,
          border: `1px solid ${C.accent}55`,
          boxShadow: "0 0 50px rgba(184,135,255,0.22)",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          zIndex: 2,
        }}
      >
        <Box
          sx={{
            position: "absolute",
            inset: 8,
            borderRadius: "50%",
            border: `1px dashed ${C.accent}40`,
            animation: `${spin} 24s linear infinite`,
            "@media (prefers-reduced-motion: reduce)": { animation: "none" },
          }}
        />
        <Box
          sx={{
            width: "68%",
            height: "68%",
            borderRadius: "50%",
            bgcolor: "rgba(184,135,255,0.12)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <HubIcon sx={{ fontSize: { xs: 36, md: 44 }, color: C.accent }} />
        </Box>
      </Box>

      {/* Agent nodes */}
      {AGENTS.map((agent, i) => {
        const { Icon } = agent;
        const isActive = active === i;
        return (
          <Box
            key={agent.api}
            tabIndex={0}
            role="button"
            aria-label={agent.name}
            onMouseEnter={() => setActive(i)}
            onMouseLeave={() => setActive(null)}
            onFocus={() => setActive(i)}
            onBlur={() => setActive(null)}
            sx={{
              position: "absolute",
              left: `${positions[i].x}%`,
              top: `${positions[i].y}%`,
              transform: `translate(-50%, -50%) scale(${isActive ? 1.12 : 1})`,
              width: { xs: 60, md: 80 },
              height: { xs: 60, md: 80 },
              borderRadius: "50%",
              bgcolor: C.surface,
              border: `1px solid ${agent.color}${isActive ? "cc" : "4d"}`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              cursor: "pointer",
              zIndex: 3,
              transition: "transform .25s, border-color .25s",
              outline: "none",
              "&:focus-visible": { outline: `2px solid ${agent.color}`, outlineOffset: 3 },
            }}
          >
            <Box
              sx={{
                width: "72%",
                height: "72%",
                borderRadius: "50%",
                bgcolor: `${agent.color}1a`,
                boxShadow: isActive ? `0 0 24px ${agent.color}55` : `0 0 16px ${agent.color}26`,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                transition: "box-shadow .25s",
              }}
            >
              <Icon sx={{ fontSize: { xs: 22, md: 28 }, color: agent.color }} />
            </Box>
          </Box>
        );
      })}

      {/* Caption */}
      <Typography
        aria-live="polite"
        sx={{
          position: "absolute",
          bottom: -8,
          left: 0,
          right: 0,
          textAlign: "center",
          fontFamily: BODY,
          fontSize: 14,
          color: active === null ? C.muted : AGENTS[active].color,
          transition: "color .25s",
          minHeight: 20,
        }}
      >
        {active === null ? "Six agents feeding one shared view" : AGENTS[active].name}
      </Typography>
    </Box>
  );
}

/* ---------- Agent list (right column) ---------- */
function AgentList({ active, setActive }) {
  return (
    <Box>
      {AGENTS.map((agent, i) => {
        const { Icon } = agent;
        const isActive = active === i;
        return (
          <Box
            key={agent.api}
            onMouseEnter={() => setActive(i)}
            onMouseLeave={() => setActive(null)}
            sx={{
              display: "flex",
              gap: 2.5,
              py: 3,
              borderTop: `1px solid ${isActive ? agent.color + "80" : C.line}`,
              transition: "border-color .25s",
              "&:last-of-type": { borderBottom: `1px solid ${C.line}` },
            }}
          >
            <Box
              sx={{
                flexShrink: 0,
                width: 40,
                height: 40,
                borderRadius: 2,
                bgcolor: `${agent.color}1a`,
                border: `1px solid ${agent.color}40`,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <Icon sx={{ fontSize: 22, color: agent.color }} />
            </Box>
            <Box>
              <Typography
                component="h3"
                sx={{ fontFamily: DISPLAY, fontWeight: 500, fontSize: 19, color: C.text, lineHeight: 1.3 }}
              >
                {agent.name}
              </Typography>
              <Typography sx={{ fontFamily: BODY, lineHeight: 1.65, color: C.muted, mt: 0.75, maxWidth: 480 }}>
                {agent.text}
              </Typography>
              <Typography sx={{ fontFamily: BODY, fontSize: 14, mt: 1.25, color: C.text }}>
                <Box component="span" sx={{ color: C.cite }}>
                  You get:{" "}
                </Box>
                {agent.output}
              </Typography>
            </Box>
          </Box>
        );
      })}
    </Box>
  );
}

/* ---------- Section ---------- */
export default function AgentsSection({ onCtaClick }) {
  const [active, setActive] = useState(null);

  return (
    <Box
      component="section"
      id="agents"
      sx={{ position: "relative", bgcolor: C.base, color: C.text, py: { xs: 9, md: 14 }, overflow: "hidden" }}
    >
      <Container maxWidth="lg" sx={{ position: "relative", zIndex: 1 }}>
        {/* Header */}
        <Box sx={{ textAlign: "center", maxWidth: 820, mx: "auto", mb: { xs: 8, md: 12 } }}>
          <Box
            sx={{
              display: "inline-flex",
              alignItems: "center",
              gap: 1,
              px: 1.75,
              py: 0.5,
              mb: 3,
              borderRadius: 99,
              bgcolor: "rgba(94,242,214,0.08)",
              border: "1px solid rgba(94,242,214,0.25)",
              color: C.cite,
              fontFamily: BODY,
              fontSize: 13,
              fontWeight: 500,
            }}
          >
            <Box
              sx={{
                width: 6,
                height: 6,
                borderRadius: "50%",
                bgcolor: C.cite,
                animation: `${pulse} 2.4s ease-in-out infinite`,
                "@media (prefers-reduced-motion: reduce)": { animation: "none" },
              }}
            />
            Multi-agent analysis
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
            }}
          >
            Six agents, one view of your{" "}
            <Box
              component="span"
              sx={{
                background: `linear-gradient(90deg, ${C.accent}, #8FA8FF 50%, ${C.cite})`,
                WebkitBackgroundClip: "text",
                backgroundClip: "text",
                WebkitTextFillColor: "transparent",
                color: "transparent",
              }}
            >
              AI visibility
            </Box>
          </Typography>

          <Typography
            sx={{
              fontFamily: BODY,
              fontSize: { xs: 17, md: 20 },
              lineHeight: 1.6,
              color: C.muted,
              maxWidth: 640,
              mx: "auto",
            }}
          >
            Each agent examines a different part of how search and AI engines see your brand. Their
            findings come together in one report, so you know what to fix first.
          </Typography>
        </Box>

        {/* Visual + list */}
        <Box
          sx={{
            display: "grid",
            gridTemplateColumns: { xs: "1fr", lg: "1fr 1fr" },
            columnGap: { lg: 10 },
            rowGap: 10,
            alignItems: "center",
          }}
        >
          <NetworkVisual active={active} setActive={setActive} />
          <AgentList active={active} setActive={setActive} />
        </Box>

        {/* Closing CTA */}
        <Box
          sx={{
            mt: { xs: 10, md: 14 },
            p: { xs: 4, md: 6 },
            textAlign: "center",
            borderRadius: 4,
            border: `1px solid ${C.line}`,
            background: `radial-gradient(ellipse at top, rgba(184,135,255,0.14), transparent 70%), ${C.surface}`,
          }}
        >
          <Typography
            sx={{
              fontFamily: BODY,
              fontSize: { xs: 18, md: 21 },
              fontWeight: 300,
              lineHeight: 1.65,
              color: C.text,
              maxWidth: 720,
              mx: "auto",
              mb: 2.5,
            }}
          >
            Knowing how search and AI engines see your brand shouldn’t mean juggling six tools and a
            week of manual checks.
          </Typography>
          <Typography
            sx={{ fontFamily: DISPLAY, fontWeight: 500, fontSize: { xs: 18, md: 20 }, color: C.cite, mb: 4 }}
          >
            That’s why we made it effortless.
          </Typography>
          <Button
            onClick={() => {
  document.getElementById("hero")?.scrollIntoView({ behavior: "smooth" });
  inputRef.current?.focus({ preventScroll: true });
}}
            variant="contained"
            disableElevation
            sx={{
              fontFamily: BODY,
              fontWeight: 600,
              textTransform: "none",
              px: 4,
              py: 1.4,
              borderRadius: 99,
              bgcolor: C.accent,
              color: C.base,
              "&:hover": { bgcolor: "#C9A2FF" },
              "&:focus-visible": { outline: `2px solid ${C.cite}`, outlineOffset: 3 },
            }}
          >
            Run all six agents on your site
          </Button>
        </Box>
      </Container>
    </Box>
  );
}