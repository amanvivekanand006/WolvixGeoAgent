import { useId, useState } from "react";
import { Box, ButtonBase, Collapse, Container, Typography } from "@mui/material";

const C = {
  base: "#10081C",
  text: "#F7F2FF",
  muted: "#C4B8D9",
  accent: "#B887FF",
  cite: "#5EF2D6",
};
const DISPLAY = "'Sora', sans-serif";
const BODY = "'Instrument Sans', sans-serif";

const FAQS = [
  ["Will Wolvix really get my site GEO optimized?",
    "It can improve your chances, but nothing is 100% certain. The agents show what may be holding you back. Results depend on the changes you make and on how each AI engine chooses its sources."],
  ["Can you guarantee that AI tools will mention my brand?",
    "No. AI engines decide what to include in their answers, and no tool controls that. Be cautious of anyone who promises it."],
  ["How soon will I see a change?",
    "There is no fixed timeline. Engines pick up updates at different speeds, and some changes may have no visible effect."],
  ["Is GEO a replacement for SEO?",
    "No. They overlap. Clear, crawlable and useful content helps with both, so keep doing your SEO."],
  ["Why do AI answers differ each time I check?",
    "AI answers can vary with wording, location, timing and model updates. Treat any single result as a snapshot, not a permanent ranking."],
  ["Does Wolvix change my website for me?",
    "The agents give you findings. You decide what to change and publish."],
];

function PlusMinus({ open }) {
  const bar = { position: "absolute", width: 14, height: 2, borderRadius: 1, bgcolor: C.text, transition: "transform .3s" };
  return (
    <Box
      aria-hidden
      sx={{ position: "relative", width: 32, height: 32, flexShrink: 0, borderRadius: "50%", bgcolor: "rgba(255,255,255,0.1)", border: "1px solid rgba(255,255,255,0.1)", display: "grid", placeItems: "center" }}
    >
      <Box sx={bar} />
      <Box sx={{ ...bar, transform: open ? "rotate(0deg)" : "rotate(90deg)" }} />
    </Box>
  );
}

export default function FaqSection() {
  const [openIndex, setOpenIndex] = useState(0);
  const id = useId();

  return (
    <Box component="section" id="faq" sx={{ bgcolor: C.base, color: C.text, py: { xs: 10, md: 12 } }}>
      <Container maxWidth="md">
        <Box sx={{ textAlign: "center", mb: { xs: 6, sm: 8 } }}>
          <Typography component="h2" sx={{ fontFamily: DISPLAY, fontWeight: 600, fontSize: { xs: "2.25rem", sm: "3rem" }, letterSpacing: "-0.03em", lineHeight: 1.15 }}>
            Your Questions, Answered
          </Typography>
          <Typography sx={{ fontFamily: BODY, fontSize: { xs: 16, sm: 18 }, color: C.muted, mt: 2 }}>
            Honest answers about what Wolvix GEO Agent can and can’t do.
          </Typography>
        </Box>

        <Box sx={{ display: "grid", gap: 2.5 }}>
          {FAQS.map(([question, answer], i) => {
            const open = openIndex === i;
            return (
              <Box
                key={question}
                sx={{
                  borderRadius: "24px",
                  overflow: "hidden",
                  border: "1px solid rgba(255,255,255,0.1)",
                  background: open
                    ? "linear-gradient(180deg, rgba(184,135,255,0.18), rgba(184,135,255,0.1) 55%, rgba(184,135,255,0.02))"
                    : "rgba(255,255,255,0.03)",
                }}
              >
                <ButtonBase
                  onClick={() => setOpenIndex(open ? -1 : i)}
                  aria-expanded={open}
                  aria-controls={`${id}-${i}`}
                  sx={{
                    width: "100%",
                    display: "flex",
                    justifyContent: "space-between",
                    gap: 3,
                    textAlign: "left",
                    px: { xs: 3, sm: 4 },
                    py: { xs: 2.5, sm: 3 },
                    "&:hover": { bgcolor: "rgba(255,255,255,0.05)" },
                    "&.Mui-focusVisible": { outline: `2px solid ${C.cite}`, outlineOffset: -4 },
                  }}
                >
                  <Typography component="span" sx={{ fontFamily: DISPLAY, fontWeight: 600, fontSize: { xs: 17, sm: 20 }, color: C.text }}>
                    {question}
                  </Typography>
                  <PlusMinus open={open} />
                </ButtonBase>
                <Collapse in={open} id={`${id}-${i}`}>
                  <Typography sx={{ fontFamily: BODY, lineHeight: 1.7, color: C.muted, px: { xs: 3, sm: 4 }, pb: { xs: 3, sm: 4 } }}>
                    {answer}
                  </Typography>
                </Collapse>
              </Box>
            );
          })}
        </Box>
      </Container>
    </Box>
  );
}