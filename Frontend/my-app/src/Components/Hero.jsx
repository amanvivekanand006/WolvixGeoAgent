// import { useEffect, useRef, useState } from "react";
// import { Box, Button, Container, Link, Stack, TextField, Typography } from "@mui/material";

// const PROJECT_ID = "p7Ff6pfTrb5Gs59C7nLC";
// const SCRIPT_SRC =
//   "https://cdn.jsdelivr.net/gh/hiunicornstudio/unicornstudio.js@v1.4.29/dist/unicornStudio.umd.js";

// const C = {
//   base: "#10081C",
//   text: "#F7F2FF",
//   muted: "#C4B8D9",
//   accent: "#B887FF",
//   cite: "#5EF2D6",
//   line: "rgba(196,184,217,0.2)",
// };
// const DISPLAY = "'Sora', sans-serif";
// const BODY = "'Instrument Sans', sans-serif";

// let scriptPromise;
// function loadUnicorn() {
//   if (window.UnicornStudio?.init) return Promise.resolve(window.UnicornStudio);
//   if (!scriptPromise) {
//     scriptPromise = new Promise((resolve, reject) => {
//       const s = document.createElement("script");
//       s.src = SCRIPT_SRC;
//       s.onload = () => resolve(window.UnicornStudio);
//       s.onerror = () => {
//         scriptPromise = undefined;
//         s.remove();
//         reject(new Error("Unicorn Studio failed to load"));
//       };
//       document.head.appendChild(s);
//     });
//   }
//   return scriptPromise;
// }

// function UnicornBackground() {
//   const ref = useRef(null);

//   useEffect(() => {
//     if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
//     let cancelled = false;
//     let mine = [];

//     loadUnicorn()
//       .then((US) => (cancelled ? [] : US.init()))
//       .then((scenes = []) => {
//         mine = scenes.filter((scene) => scene.element === ref.current);
//         if (cancelled) mine.forEach((scene) => scene.destroy());
//       })
//       .catch(console.warn); // the solid background remains as a fallback

//     return () => {
//       cancelled = true;
//       mine.forEach((scene) => scene.destroy());
//     };
//   }, []);

//   return (
//     <Box aria-hidden sx={{ position: "absolute", inset: 0 }}>
//       <Box ref={ref} data-us-project={PROJECT_ID} sx={{ width: "100%", height: "100%" }} />
//       {/* darkens the scene so text stays readable */}
//       <Box
//         sx={{
//           position: "absolute",
//           inset: 0,
//           background: `linear-gradient(90deg, ${C.base}E6 0%, ${C.base}99 55%, ${C.base}66 100%)`,
//         }}
//       />
//     </Box>
//   );
// }

// function AnswerPreview() {
//   return (
//     <Box
//       sx={{
//         p: { xs: 2.5, md: 3.5 },
//         borderRadius: 4,
//         border: `1px solid ${C.line}`,
//         bgcolor: "rgba(30,16,50,0.72)",
//         backdropFilter: "blur(16px)",
//       }}
//     >
//       <Typography
//         sx={{
//           ml: "auto",
//           width: "fit-content",
//           px: 2,
//           py: 1,
//           mb: 3,
//           borderRadius: "16px 16px 4px 16px",
//           bgcolor: "rgba(184,135,255,0.18)",
//           fontFamily: BODY,
//         }}
//       >
//         What’s the best tool for my team?
//       </Typography>
//       <Typography sx={{ fontFamily: BODY, lineHeight: 1.8, color: C.muted }}>
//         Several options fit, depending on your needs. A strong choice is{" "}
//         <Box component="mark" sx={{ bgcolor: C.cite, color: C.base, px: 0.75, borderRadius: 1 }}>
//           your brand
//         </Box>
//         , which is known for clear documentation and fast setup.
//         <Box component="sup" sx={{ color: C.cite, ml: 0.5 }}>1</Box>
//       </Typography>
//       <Box sx={{ mt: 3, pt: 2, borderTop: `1px solid ${C.line}` }}>
//         <Typography sx={{ fontFamily: BODY, fontSize: 14 }}>
//           <Box component="span" sx={{ color: C.cite, mr: 1 }}>1</Box>
//           yourwebsite.com/product
//         </Typography>
//         <Typography sx={{ fontFamily: BODY, fontSize: 12, color: C.muted, mt: 1.5 }}>
//           Illustrative example of an AI answer that cites you.
//         </Typography>
//       </Box>
//     </Box>
//   );
// }

// // Targets must match the section ids in your other components.
// const NAV = [
//   ["Why GEO", "#why-geo"],
//   ["Agents", "#agents"],
//   ["Who it’s for", "#who-its-for"],
//   ["FAQ", "#faq"],
// ];

// function Header({ onCta }) {
//   return (
//     <Box component="header" sx={{ position: "absolute", top: 16, left: 0, right: 0, zIndex: 2 }}>
//       <Container maxWidth="lg">
//         <Box
//           sx={{
//             display: "flex",
//             alignItems: "center",
//             justifyContent: "space-between",
//             gap: 2,
//             py: 1.5,
//             px: { xs: 2, sm: 3 },
//             borderRadius: "999px",
//             border: "1px solid rgba(255,255,255,0.1)",
//             bgcolor: "rgba(255,255,255,0.05)",
//             backdropFilter: "blur(16px)",
//             boxShadow: "0 20px 40px rgba(0,0,0,0.3)",
//           }}
//         >
//           <Link href="/" underline="none" sx={{ fontFamily: DISPLAY, fontWeight: 600, fontSize: 20, color: C.text }}>
//             Wolvix<Box component="span" sx={{ color: C.accent }}> GEO Agent</Box>
//           </Link>

//           <Box component="nav" aria-label="Main" sx={{ display: { xs: "none", md: "flex" }, gap: 4 }}>
//             {NAV.map(([label, href]) => (
//               <Link
//                 key={label}
//                 href={href}
//                 underline="none"
//                 sx={{ fontFamily: BODY, fontSize: 14, fontWeight: 500, color: C.muted, "&:hover": { color: C.text } }}
//               >
//                 {label}
//               </Link>
//             ))}
//           </Box>

//           <Button
//             onClick={onCta}
//             sx={{
//               borderRadius: "999px",
//               px: 2,
//               textTransform: "none",
//               fontFamily: BODY,
//               fontWeight: 600,
//               bgcolor: C.text,
//               color: C.base,
//               "&:hover": { bgcolor: C.accent },
//               "&.Mui-focusVisible": { outline: `2px solid ${C.cite}`, outlineOffset: 2 },
//             }}
//           >
//             Get started
//           </Button>
//         </Box>
//       </Container>
//     </Box>
//   );
// }

// export default function WolvixHero({ onAnalyze }) {
//   const [url, setUrl] = useState("");
//   const [loading, setLoading] = useState(false);
//   const [error, setError] = useState("");
//   const inputRef = useRef(null);

//   const handleSubmit = async (e) => {
//     e.preventDefault();
//     const value = url.trim();
//     if (!/^(https?:\/\/)?[^\s/]+\.[^\s/]{2,}(\/\S*)?$/i.test(value)) {
//       setError("Enter a website address, like example.com");
//       return;
//     }
//     setError("");
//     setLoading(true);
//     try {
//       await onAnalyze?.(/^https?:\/\//i.test(value) ? value : `https://${value}`);
//     } catch {
//       setError("The analysis could not start. Try again.");
//     } finally {
//       setLoading(false);
//     }
//   };

//   return (
//     <Box
//       component="section"
//       sx={{
//         position: "relative",
//         overflow: "hidden",
//         minHeight: "100svh",
//         display: "flex",
//         alignItems: "center",
//         bgcolor: C.base,
//         color: C.text,
//         pt: { xs: 14, md: 16 },
//         pb: { xs: 8, md: 10 },
//       }}
//     >
//       <link
//         rel="stylesheet"
//         href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&family=Sora:wght@500;600&display=swap"
//       />
//       <UnicornBackground />
//       <Header onCta={() => inputRef.current?.focus()} />

//       <Container maxWidth="lg" sx={{ position: "relative" }}>
//         <Box
//           sx={{
//             display: "grid",
//             gridTemplateColumns: { xs: "minmax(0,1fr)", md: "minmax(0,7fr) minmax(0,5fr)" },
//             gap: { xs: 6, md: 8 },
//             alignItems: "center",
//           }}
//         >
//           <Box>
//             <Typography sx={{ fontFamily: DISPLAY, fontWeight: 600, color: C.accent, mb: 2 }}>
//               Wolvix GEO Agent
//             </Typography>
//             <Typography
//               component="h1"
//               sx={{
//                 fontFamily: DISPLAY,
//                 fontWeight: 600,
//                 fontSize: { xs: "2.5rem", sm: "3.25rem", lg: "4rem" },
//                 lineHeight: 1.1,
//                 letterSpacing: "-0.035em",
//               }}
//             >
//               Get your brand into the answers AI gives
//             </Typography>
//             <Typography
//               sx={{ fontFamily: BODY, fontSize: 18, lineHeight: 1.65, color: C.muted, mt: 3, maxWidth: 540 }}
//             >
//               An autonomous Generative Engine Optimization platform that helps your content get
//               found and cited by AI engines such as ChatGPT, Gemini and Perplexity.
//             </Typography>

//             <Stack
//               component="form"
//               noValidate
//               onSubmit={handleSubmit}
//               direction={{ xs: "column", sm: "row" }}
//               spacing={1.5}
//               sx={{ mt: 4, maxWidth: 560, alignItems: "flex-start" }}
//             >
//               <TextField
//                 inputRef={inputRef}
//                 fullWidth
//                 value={url}
//                 onChange={(e) => setUrl(e.target.value)}
//                 placeholder="yourwebsite.com"
//                 slotProps={{ htmlInput: { "aria-label": "Your website address", inputMode: "url" } }}
//                 error={Boolean(error)}
//                 helperText={error}
//                 sx={{
//                   "& .MuiOutlinedInput-root": {
//                     height: 56,
//                     color: C.text,
//                     fontFamily: BODY,
//                     borderRadius: 3,
//                     bgcolor: "rgba(16,8,28,0.7)",
//                     "& fieldset": { borderColor: C.line },
//                     "&:hover fieldset, &.Mui-focused fieldset": { borderColor: C.accent },
//                   },
//                 }}
//               />
//               <Button
//                 type="submit"
//                 disabled={loading}
//                 variant="contained"
//                 disableElevation
//                 sx={{
//                   height: 56,
//                   px: 4,
//                   flexShrink: 0,
//                   width: { xs: "100%", sm: "auto" },
//                   borderRadius: 3,
//                   textTransform: "none",
//                   fontFamily: BODY,
//                   fontWeight: 600,
//                   fontSize: 16,
//                   bgcolor: C.accent,
//                   color: C.base,
//                   "&:hover": { bgcolor: C.text },
//                   "&.Mui-focusVisible": { outline: `3px solid ${C.cite}`, outlineOffset: 2 },
//                   "&.Mui-disabled": { bgcolor: C.muted, color: C.base },
//                 }}
//               >
//                 {loading ? "Analyzing…" : "Analyze my site"}
//               </Button>
//             </Stack>
//           </Box>

//           <AnswerPreview />
//         </Box>
//       </Container>
//     </Box>
//   );
// }


























































import { useEffect, useRef, useState } from "react";
import { Box, Button, Container, Link, Typography } from "@mui/material";
import AnalysisForm from "./Analysisform";
import AnalysisReport from "./Analysisreport";
import logo from "../assets/3.png"

const PROJECT_ID = "p7Ff6pfTrb5Gs59C7nLC";
const SCRIPT_SRC =
  "https://cdn.jsdelivr.net/gh/hiunicornstudio/unicornstudio.js@v1.4.29/dist/unicornStudio.umd.js";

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

let scriptPromise;
function loadUnicorn() {
  if (window.UnicornStudio?.init) return Promise.resolve(window.UnicornStudio);
  if (!scriptPromise) {
    scriptPromise = new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = SCRIPT_SRC;
      s.onload = () => resolve(window.UnicornStudio);
      s.onerror = () => {
        scriptPromise = undefined;
        s.remove();
        reject(new Error("Unicorn Studio failed to load"));
      };
      document.head.appendChild(s);
    });
  }
  return scriptPromise;
}

function UnicornBackground() {
  const ref = useRef(null);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let cancelled = false;
    let mine = [];

    loadUnicorn()
      .then((US) => (cancelled ? [] : US.init()))
      .then((scenes = []) => {
        mine = scenes.filter((scene) => scene.element === ref.current);
        if (cancelled) mine.forEach((scene) => scene.destroy());
      })
      .catch(console.warn); // the solid background remains as a fallback

    return () => {
      cancelled = true;
      mine.forEach((scene) => scene.destroy());
    };
  }, []);

  return (
    <Box aria-hidden sx={{ position: "absolute", inset: 0 }}>
      <Box ref={ref} data-us-project={PROJECT_ID} sx={{ width: "100%", height: "100%" }} />
      {/* darkens the scene so text stays readable */}
      <Box
        sx={{
          position: "absolute",
          inset: 0,
          background: `linear-gradient(90deg, ${C.base}E6 0%, ${C.base}99 55%, ${C.base}66 100%)`,
        }}
      />
    </Box>
  );
}

function AnswerPreview() {
  return (
    <Box
      sx={{
        p: { xs: 2.5, md: 3.5 },
        borderRadius: 4,
        border: `1px solid ${C.line}`,
        bgcolor: "rgba(30,16,50,0.72)",
        backdropFilter: "blur(16px)",
      }}
    >
      <Typography
        sx={{
          ml: "auto",
          width: "fit-content",
          px: 2,
          py: 1,
          mb: 3,
          borderRadius: "16px 16px 4px 16px",
          bgcolor: "rgba(184,135,255,0.18)",
          fontFamily: BODY,
        }}
      >
        What’s the best tool for my team?
      </Typography>
      <Typography sx={{ fontFamily: BODY, lineHeight: 1.8, color: C.muted }}>
        Several options fit, depending on your needs. A strong choice is{" "}
        <Box component="mark" sx={{ bgcolor: C.cite, color: C.base, px: 0.75, borderRadius: 1 }}>
          your brand
        </Box>
        , which is known for clear documentation and fast setup.
        <Box component="sup" sx={{ color: C.cite, ml: 0.5 }}>1</Box>
      </Typography>
      <Box sx={{ mt: 3, pt: 2, borderTop: `1px solid ${C.line}` }}>
        <Typography sx={{ fontFamily: BODY, fontSize: 14 }}>
          <Box component="span" sx={{ color: C.cite, mr: 1 }}>1</Box>
          yourwebsite.com/product
        </Typography>
        <Typography sx={{ fontFamily: BODY, fontSize: 12, color: C.muted, mt: 1.5 }}>
          Illustrative example of an AI answer that cites you.
        </Typography>
      </Box>
    </Box>
  );
}

// Targets must match the section ids in your other components.
const NAV = [
  ["Why GEO", "#why-geo"],
  ["Agents", "#agents"],
  ["Who it’s for", "#who-its-for"],
  ["FAQ", "#faq"],
];

function Header({ onCta }) {
  return (
    <Box component="header" sx={{ position: "absolute", top: 16, left: 0, right: 0, zIndex: 2 }}>
      <Container maxWidth="lg">
        <Box
          sx={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 2,
            py: 1.5,
            px: { xs: 2, sm: 3 },
            borderRadius: "999px",
            border: "1px solid rgba(255,255,255,0.1)",
            bgcolor: "rgba(255,255,255,0.05)",
            backdropFilter: "blur(16px)",
            boxShadow: "0 20px 40px rgba(0,0,0,0.3)",
          }}
        >
          {/* <Link href="/" underline="none" sx={{ fontFamily: DISPLAY, fontWeight: 600, fontSize: 20, color: C.text }}>           
            Wolvix<Box component="span" sx={{ color: C.accent }}> GEO Agent</Box>
          </Link> */}

          <Link
  href="/"
  underline="none"
  sx={{ display: "flex", alignItems: "center", gap: 1, fontFamily: DISPLAY, fontWeight: 600, fontSize: { xs: 17, sm: 20 }, color: C.text }}
>
  <Box component="img" src={logo} alt="" sx={{ height: 32, width: "auto" }} />
  <span>
    Wolvix<Box component="span" sx={{ color: C.accent }}> GEO Agent</Box>
  </span>
</Link>

          <Box component="nav" aria-label="Main" sx={{ display: { xs: "none", md: "flex" }, gap: 4 }}>
            {NAV.map(([label, href]) => (
              <Link
                key={label}
                href={href}
                underline="none"
                sx={{ fontFamily: BODY, fontSize: 14, fontWeight: 500, color: C.muted, "&:hover": { color: C.text } }}
              >
                {label}
              </Link>
            ))}
          </Box>

          <Button
            onClick={onCta}
            sx={{
              borderRadius: "999px",
              px: 2,
              textTransform: "none",
              fontFamily: BODY,
              fontWeight: 600,
              bgcolor: C.text,
              color: C.base,
              "&:hover": { bgcolor: C.accent },
              "&.Mui-focusVisible": { outline: `2px solid ${C.cite}`, outlineOffset: 2 },
            }}
          >
            Get started
          </Button>
        </Box>
      </Container>
    </Box>
  );
}

export default function WolvixHero() {
  const [result, setResult] = useState(null);
  const inputRef = useRef(null);

  useEffect(() => {
    if (result) document.getElementById("report")?.scrollIntoView({ behavior: "smooth" });
  }, [result]);

  return (
    <>
    <Box
      component="section"
      id="hero"
      sx={{
        position: "relative",
        overflow: "hidden",
        minHeight: "100svh",
        display: "flex",
        alignItems: "center",
        bgcolor: C.base,
        color: C.text,
        pt: { xs: 14, md: 16 },
        pb: { xs: 8, md: 10 },
      }}
    >
      <link
        rel="stylesheet"
        href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&family=Sora:wght@500;600&display=swap"
      />
      <UnicornBackground />
      <Header onCta={() => inputRef.current?.focus()} />

      <Container maxWidth="lg" sx={{ position: "relative" }}>
        <Box
          sx={{
            display: "grid",
            gridTemplateColumns: { xs: "minmax(0,1fr)", md: "minmax(0,7fr) minmax(0,5fr)" },
            gap: { xs: 6, md: 8 },
            alignItems: "center",
          }}
        >
          <Box>
            <Typography sx={{ fontFamily: DISPLAY, fontWeight: 600, color: C.accent, mb: 2 }}>
              Wolvix GEO Agent
            </Typography>
            <Typography
              component="h1"
              sx={{
                fontFamily: DISPLAY,
                fontWeight: 600,
                fontSize: { xs: "2.5rem", sm: "3.25rem", lg: "4rem" },
                lineHeight: 1.1,
                letterSpacing: "-0.035em",
              }}
            >
              Get your brand into the answers AI gives
            </Typography>
            <Typography
              sx={{ fontFamily: BODY, fontSize: 18, lineHeight: 1.65, color: C.muted, mt: 3, maxWidth: 540 }}
            >
              An autonomous Generative Engine Optimization platform that helps your content get
              found and cited by AI engines such as ChatGPT, Gemini and Perplexity.
            </Typography>

            <AnalysisForm inputRef={inputRef} onResult={setResult} />
          </Box>

          <AnswerPreview />
        </Box>
      </Container>
    </Box>
    {result && <AnalysisReport data={result} />}
    </>
  );
}







































