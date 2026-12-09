import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Box, ButtonBase, Container, Typography } from "@mui/material";
import ForumOutlinedIcon from "@mui/icons-material/ForumOutlined";
import FormatQuoteOutlinedIcon from "@mui/icons-material/FormatQuoteOutlined";
import geo from '../assets/geo.jpg'
const C = {
  base: "#10081C",
  text: "#F7F2FF",
  muted: "#C4B8D9",
  accent: "#B887FF",
  cite: "#5EF2D6",
  line: "rgba(196,184,217,0.2)",
};
const DISPLAY = "'Sora', sans-serif";
const BODY = "'Instrument Sans', sans-serif";
const EASE = "cubic-bezier(0.16,1,0.3,1)";
const NO_MOTION = "@media (prefers-reduced-motion: reduce)";

const POINTS = [
  {
    Icon: ForumOutlinedIcon,
    title: "Answers are replacing link lists",
    text: "More people ask AI a question and read the answer without opening a list of links.",
    status: "Missing",
    note: "Your site can do well in search and still be left out of the AI answer.",
  },
  {
    Icon: FormatQuoteOutlinedIcon,
    title: "Being cited puts you in the running",
    text: "GEO makes your content easier for AI engines to reach, understand and cite.",
    status: "Can improve",
    note: "Clear, crawlable content improves your chances of being cited. It is not a guarantee.",
  },
];

function useInView() {
  const ref = useRef(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        setSeen(true);
        observer.disconnect();
      }
    }, { threshold: 0.3 });
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return [ref, seen];
}

function RevealLine({ show, delay, color, children }) {
  return (
    <Box component="span" sx={{ display: "block", overflow: "hidden", pb: 0.75 }}>
      <Box
        component="span"
        sx={{
          display: "block",
          color,
          transform: show ? "none" : "translateY(120%)",
          transition: `transform 1s ${EASE} ${delay}ms`,
          [NO_MOTION]: { transform: "none", transition: "none" },
        }}
      >
        {children}
      </Box>
    </Box>
  );
}

const Row = ({ label, value, color }) => (
  <Box sx={{ display: "flex", justifyContent: "space-between", gap: 3, fontFamily: BODY, fontSize: 13 }}>
    <span>{label}</span>
    <Box component="span" sx={{ color }}>{value}</Box>
  </Box>
);

const glass = {
  p: 2,
  borderRadius: 2,
  bgcolor: "rgba(16,8,28,0.85)",
  border: "1px solid rgba(184,135,255,0.4)",
  backdropFilter: "blur(12px)",
};

export default function WhyGeoMatters({ imageSrc = geo, imageAlt = "" }) {
  const [headRef, seen] = useInView();
  const [active, setActive] = useState(0);
  const [box, setBox] = useState({ top: 0, height: 0 });
  const items = useRef([]);

  useLayoutEffect(() => {
    const el = items.current[active];
    const measure = () => setBox({ top: el.offsetTop, height: el.offsetHeight });
    const observer = new ResizeObserver(measure);
    observer.observe(el.parentElement);
    measure();
    return () => observer.disconnect();
  }, [active]);

  return (
    <Box component="section" id="why-geo" sx={{ bgcolor: C.base, color: C.text, py: { xs: 10, md: 14 } }}>
      <Container maxWidth="lg">
        <Box ref={headRef} sx={{ textAlign: "center", maxWidth: 860, mx: "auto" }}>
          <Typography sx={{ fontFamily: BODY, fontSize: 12, letterSpacing: "0.2em", textTransform: "uppercase", color: C.accent, mb: 3 }}>
            Why GEO matters
          </Typography>
          <Typography component="h2" sx={{ fontFamily: DISPLAY, fontSize: { xs: "2.1rem", md: "3.5rem" }, lineHeight: 1.1, letterSpacing: "-0.03em", mb: 3 }}>
            <RevealLine show={seen} delay={100}>Your buyers are asking AI</RevealLine>
            <RevealLine show={seen} delay={300} color={C.accent}>Is your brand in the answer?</RevealLine>
          </Typography>
          <Typography sx={{ fontFamily: BODY, fontSize: 18, lineHeight: 1.7, color: C.muted, maxWidth: 640, mx: "auto" }}>
            If AI names a competitor instead of you, the buyer may never hear about your business.
          </Typography>
        </Box>

        <Box sx={{ height: "1px", bgcolor: C.line, my: 6 }} />

        <Box sx={{ display: "grid", gridTemplateColumns: { xs: "minmax(0,1fr)", md: "minmax(0,7fr) minmax(0,5fr)" }, gap: { xs: 6, md: 8 }, alignItems: "center" }}>
          <Box
            sx={{
              position: "relative",
              minHeight: 360,
              aspectRatio: { sm: "4 / 3" },
              borderRadius: 4,
              overflow: "hidden",
              border: `1px solid ${C.line}`,
              background: "radial-gradient(circle at 25% 75%, #6D35C9 0%, #2A1550 40%, #170C29 100%)",
            }}
          >
            {imageSrc && (
              <Box component="img" src={imageSrc} alt={imageAlt} sx={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover" }} />
            )}
            <Box sx={{ position: "absolute", inset: { xs: 16, md: 24 }, border: "1px solid rgba(255,255,255,0.2)", borderRadius: "12px 48px 12px 12px", pointerEvents: "none" }} />
            <Box sx={{ position: "absolute", right: { xs: 28, md: 48 }, top: "22%", width: 270, maxWidth: "calc(100% - 56px)", display: "grid", gap: 1.5 }}>
              <Box sx={{ ...glass, display: "grid", gap: 1 }}>
                <Row label="Competitor" value="Cited" color={C.cite} />
                <Row label="Your brand" value={POINTS[active].status} color={C.accent} />
              </Box>
              <Box sx={glass} aria-live="polite">
                <Typography sx={{ fontFamily: BODY, fontSize: 13, lineHeight: 1.6, color: C.muted }}>
                  {POINTS[active].note}
                </Typography>
                <Typography sx={{ fontFamily: BODY, fontSize: 11, color: C.muted, mt: 1 }}>
                  Illustrative example
                </Typography>
              </Box>
            </Box>
          </Box>

          <Box>
            <Typography component="h3" sx={{ fontFamily: DISPLAY, fontSize: { xs: "1.75rem", md: "2.25rem" }, letterSpacing: "-0.02em", mb: 2 }}>
              What GEO changes
            </Typography>
            <Typography sx={{ fontFamily: BODY, lineHeight: 1.7, color: C.muted, mb: 4 }}>
              Generative Engine Optimization focuses on how AI engines read and use your content.
            </Typography>

            <Box sx={{ position: "relative", p: 1, borderRadius: 4, border: `1px solid ${C.line}` }}>
              <Box
                aria-hidden
                sx={{
                  position: "absolute",
                  top: 0,
                  left: 8,
                  right: 8,
                  height: box.height,
                  transform: `translateY(${box.top}px)`,
                  transition: `transform .5s ${EASE}, height .5s ${EASE}`,
                  borderRadius: 3,
                  bgcolor: "rgba(184,135,255,0.12)",
                  border: `1px solid ${C.accent}`,
                  [NO_MOTION]: { transition: "none" },
                }}
              />
              {POINTS.map(({ Icon, title, text }, i) => (
                <ButtonBase
                  key={title}
                  ref={(el) => { items.current[i] = el; }}
                  onClick={() => setActive(i)}
                  aria-pressed={active === i}
                  sx={{ position: "relative", display: "block", width: "100%", textAlign: "left", p: 3, borderRadius: 3, "&.Mui-focusVisible": { outline: `2px solid ${C.cite}` } }}
                >
                  <Box sx={{ display: "flex", alignItems: "center", gap: 2, mb: 1 }}>
                    <Icon sx={{ color: active === i ? C.accent : C.muted }} />
                    <Typography component="span" sx={{ fontFamily: DISPLAY, color: C.text }}>{title}</Typography>
                  </Box>
                  <Typography component="span" sx={{ display: "block", pl: 5, fontFamily: BODY, fontSize: 14, lineHeight: 1.6, color: C.muted }}>
                    {text}
                  </Typography>
                </ButtonBase>
              ))}
            </Box>
          </Box>
        </Box>
      </Container>
    </Box>
  );
}