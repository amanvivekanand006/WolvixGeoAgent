import { Box, Container, Typography, Link, SvgIcon } from "@mui/material";
import { keyframes } from "@mui/material/styles";

/* ---------- Brand tokens ---------- */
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

/* ---------- Edit these ---------- */
const BRAND = "Wolvix GEO Agent"; // product name
const EMAIL = "hello@yourdomain.com"; // contact address

const PRODUCT_LINKS = [
  { label: "Agents", href: "#agents" },
  { label: "Who it’s for", href: "#who-its-for" },
];

const AGENT_LINKS = [
  "Website Audit",
  "AI Readiness",
  "Visibility",
  "AI Evaluation",
  "Competitor Intelligence",
  "AI Search",
];

const pulse = keyframes`0%,100% { opacity: .4; } 50% { opacity: 1; }`;

function ArrowRightIcon(props) {
  return (
    <SvgIcon
      {...props}
      viewBox="0 0 24 24"
      sx={{ fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round", ...props.sx }}
    >
      <path d="M5 12h14m-7-7l7 7l-7 7" />
    </SvgIcon>
  );
}

const linkSx = {
  fontFamily: BODY,
  fontSize: 12,
  textTransform: "uppercase",
  letterSpacing: "0.14em",
  color: C.muted,
  textDecoration: "none",
  transition: "color .2s",
  "&:hover": { color: C.accent },
  "&:focus-visible": { outline: `2px solid ${C.cite}`, outlineOffset: 3, borderRadius: 0.5 },
};

function Column({ title, children }) {
  return (
    <Box>
      <Typography
        component="h4"
        sx={{ fontFamily: DISPLAY, fontWeight: 500, fontSize: 14, color: C.text, mb: 3 }}
      >
        {title}
      </Typography>
      <Box component="ul" sx={{ listStyle: "none", m: 0, p: 0, display: "grid", gap: 2 }}>
        {children}
      </Box>
    </Box>
  );
}

export default function Footer() {
  return (
    <Box
      component="footer"
      sx={{
        position: "relative",
        overflow: "hidden",
        bgcolor: "#0A0412", // a touch darker than base to close the page
        color: C.text,
        borderTop: `1px solid ${C.line}`,
        pt: { xs: 10, md: 16 },
        pb: 6,
      }}
    >
      {/* Giant watermark */}
      <Box
        aria-hidden="true"
        sx={{
          position: "absolute",
          top: "38%",
          left: "50%",
          transform: "translate(-50%, -50%)",
          width: "100%",
          textAlign: "center",
          pointerEvents: "none",
          userSelect: "none",
          zIndex: 0,
        }}
      >
        <Typography
          component="span"
          sx={{
            display: "block",
            fontFamily: DISPLAY,
            fontWeight: 700,
            fontSize: "16vw",
            lineHeight: 1,
            letterSpacing: "-0.04em",
            color: "rgba(184,135,255,0.045)",
            whiteSpace: "nowrap",
          }}
        >
          {BRAND}
        </Typography>
      </Box>

      <Container maxWidth="lg" sx={{ position: "relative", zIndex: 1 }}>
        <Box
          sx={{
            display: "grid",
            gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr", md: "repeat(12, 1fr)" },
            gap: { xs: 6, md: 4 },
            mb: { xs: 8, md: 12 },
          }}
        >
          {/* Brand */}
          <Box sx={{ gridColumn: { xs: "auto", sm: "1 / -1", md: "span 4" } }}>
            <Typography
              component="span"
              sx={{ display: "block", fontFamily: DISPLAY, fontWeight: 600, fontSize: 26, mb: 2.5 }}
            >
              {BRAND}
            </Typography>
            <Typography
              sx={{ fontFamily: BODY, fontSize: 14, lineHeight: 1.7, color: C.muted, maxWidth: 320 }}
            >
              Six agents that show how search and AI engines see your brand, and what to work on first.
            </Typography>
          </Box>

          {/* Product */}
          <Box sx={{ gridColumn: { md: "6 / span 2" } }}>
            <Column title="Product">
              {PRODUCT_LINKS.map((l) => (
                <li key={l.href}>
                  <Link href={l.href} underline="none" sx={linkSx}>
                    {l.label}
                  </Link>
                </li>
              ))}
            </Column>
          </Box>

          {/* Agents */}
          <Box sx={{ gridColumn: { md: "span 2" } }}>
            <Column title="Agents">
              {AGENT_LINKS.map((name) => (
                <li key={name}>
                  <Link href="#agents" underline="none" sx={linkSx}>
                    {name}
                  </Link>
                </li>
              ))}
            </Column>
          </Box>

          {/* Contact */}
          <Box sx={{ gridColumn: { md: "span 3" } }}>
            <Typography
              component="h4"
              sx={{ fontFamily: DISPLAY, fontWeight: 500, fontSize: 14, color: C.text, mb: 3 }}
            >
              Get in touch
            </Typography>
            <Typography sx={{ fontFamily: BODY, fontSize: 13, lineHeight: 1.7, color: C.muted, mb: 2 }}>
              Questions, or want to see your own AI visibility report? Drop us a line.
            </Typography>
            <Link
              href={`mailto:${EMAIL}`}
              underline="none"
              sx={{
                display: "inline-flex",
                alignItems: "center",
                gap: 1,
                color: C.cite,
                transition: "color .2s",
                "&:hover": { color: C.text },
                "&:focus-visible": { outline: `2px solid ${C.cite}`, outlineOffset: 3, borderRadius: 0.5 },
              }}
            >
              <Typography
                component="span"
                sx={{ fontFamily: BODY, fontSize: 12, textTransform: "uppercase", letterSpacing: "0.14em" }}
              >
                Email us
              </Typography>
              <ArrowRightIcon sx={{ fontSize: 16 }} />
            </Link>
          </Box>
        </Box>

        {/* Bottom bar */}
        <Box
          sx={{
            display: "flex",
            flexDirection: { xs: "column", md: "row" },
            alignItems: "center",
            justifyContent: "space-between",
            gap: 2,
            pt: 4,
            borderTop: `1px solid ${C.line}`,
          }}
        >
          <Typography
            sx={{ fontFamily: BODY, fontSize: 11, textTransform: "uppercase", letterSpacing: "0.14em", color: "rgba(196,184,217,0.6)" }}
          >
            © {new Date().getFullYear()} {BRAND}. All rights reserved.
          </Typography>
          <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
            <Box
              sx={{
                width: 8,
                height: 8,
                borderRadius: "50%",
                bgcolor: C.cite,
                animation: `${pulse} 2.4s ease-in-out infinite`,
                "@media (prefers-reduced-motion: reduce)": { animation: "none" },
              }}
            />
            <Typography
              sx={{ fontFamily: BODY, fontSize: 11, textTransform: "uppercase", letterSpacing: "0.1em", color: C.muted }}
            >
              Six agents ready
            </Typography>
          </Box>
        </Box>
      </Container>
    </Box>
  );
}