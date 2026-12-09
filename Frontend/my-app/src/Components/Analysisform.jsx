import { useState } from "react";
import { Box, Button, IconButton, LinearProgress, MenuItem, TextField, Tooltip, Typography } from "@mui/material";
import api from "../axios_instance/axio.js";
import { C, BODY } from "./theme";

const GOALS = {
  standard: "Perform a standard GEO analysis of this website. Identify important on-page SEO issues, AI search readiness, and opportunities to improve search visibility.",
  comprehensive: "Run a comprehensive GEO analysis and identify the highest-impact improvements.",
};
const MAX_PROMPTS = 3;

const field = {
  "& .MuiOutlinedInput-root": { color: C.text, borderRadius: 3, bgcolor: "rgba(16,8,28,0.75)", "& fieldset": { borderColor: C.line } },
  "& .MuiInputLabel-root, & .MuiFormHelperText-root, & .MuiSelect-icon": { color: C.muted },
};

const help = (
  <Box sx={{ fontSize: 13, lineHeight: 1.6, p: 0.5 }}>
    <b>Standard:</b> focuses on on-page SEO, AI search readiness and ways to improve visibility. Uses the server’s default country and brand detection.
    <br /><br />
    <b>Comprehensive:</b> looks for the highest-impact improvements overall, for the country and brand name you choose.
  </Box>
);

export default function AnalysisForm({ inputRef, onResult }) {
  const [form, setForm] = useState({ url: "", mode: "standard", prompts: "", country: "IN", brand: "" });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));
  const full = form.mode === "comprehensive";

  const submit = async (e) => {
    e.preventDefault();
    const raw = form.url.trim();
    const prompts = form.prompts.split("\n").map((p) => p.trim()).filter(Boolean);
    if (!/^(https?:\/\/)?[^\s/]+\.[^\s/]{2,}(\/\S*)?$/i.test(raw)) return setError("Enter a website address, like example.com");
    if (!prompts.length || prompts.length > MAX_PROMPTS) return setError(`Enter 1 to ${MAX_PROMPTS} search questions, one per line`);

    const brands = form.brand.split(",").map((b) => b.trim()).filter(Boolean);
    const body = {
      url: /^https?:\/\//i.test(raw) ? raw : `https://${raw}`,
      goal: GOALS[form.mode],
      prompts,
      ...(full && {
        country: form.country,
        ...(brands.length && { brand_names: brands }),
        ai_answer_runs: 1,
        competitor_prompts: 1,
        max_competitors: 3,
      }),
    };

    setError("");
    setLoading(true);
    onResult(null);
    try {
      const { data } = await api.post("/api/agent/analyze", body);
      if (!data?.success) throw new Error("The analysis did not complete.");
      onResult(data);
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(
        err.code === "ECONNABORTED" ? "The analysis took too long. Try again."
          : typeof detail === "string" ? detail
          : err.response ? `The server returned an error (${err.response.status}).`
          : err.message === "Network Error" ? "Cannot reach the server. Check that the backend is running and CORS is enabled."
          : err.message
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <Box component="form" noValidate onSubmit={submit} sx={{ mt: 4, maxWidth: 600, display: "grid", gap: 2, fontFamily: BODY }}>
      <TextField label="Website URL" value={form.url} onChange={set("url")} inputRef={inputRef} sx={field} />
      <Box sx={{ display: "flex", gap: 1, alignItems: "center" }}>
        <TextField select fullWidth label="Analysis type" value={form.mode} onChange={set("mode")} sx={field}>
          <MenuItem value="standard">Standard analysis</MenuItem>
          <MenuItem value="comprehensive">Comprehensive analysis</MenuItem>
        </TextField>
        <Tooltip title={help} arrow enterTouchDelay={0} leaveTouchDelay={8000}>
          <IconButton aria-label="Compare analysis types" sx={{ color: C.accent, border: `1px solid ${C.line}`, width: 40, height: 40, fontStyle: "italic", fontSize: 18 }}>i</IconButton>
        </Tooltip>
      </Box>
      {/* <TextField multiline minRows={2} label="What would your customers ask?" helperText="One question per line" value={form.prompts} onChange={set("prompts")} sx={field} /> */}
      <TextField
  multiline
  minRows={3}
  label="What would your customers ask?"
  placeholder={"Best dentist in Hyderabad\nAffordable wedding photographers near me"}
  helperText="Type what a customer would ask Google or ChatGPT to find a business like yours. Don't include your business name. One question per line, up to 3."
  value={form.prompts}
  onChange={set("prompts")}
  slotProps={{ inputLabel: { shrink: true } }}
  sx={field}
/>
      
      {full && (
        <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", sm: "2fr 1fr" }, gap: 2 }}>
          {/* <TextField label="Brand name(s)" placeholder="Comma separated" value={form.brand} onChange={set("brand")} sx={field} /> */}
          <TextField
  label="Your business name"
  placeholder="e.g. Wolvix Studio, WolvixStudio"
  helperText="The name customers know you by. Add other spellings separated by commas."
  value={form.brand}
  onChange={set("brand")}
  slotProps={{ inputLabel: { shrink: true } }}
  sx={field}
/>
          
          <TextField select label="Country" value={form.country} onChange={set("country")} sx={field}>
            {[["IN", "India"], ["US", "United States"], ["GB", "United Kingdom"], ["AE", "UAE"], ["CA", "Canada"], ["AU", "Australia"]].map(([v, l]) => (
              <MenuItem key={v} value={v}>{l}</MenuItem>
            ))}
          </TextField>
        </Box>
      )}
      <Button type="submit" disabled={loading} sx={{ height: 52, borderRadius: 3, textTransform: "none", fontSize: 16, fontWeight: 600, bgcolor: C.accent, color: C.base, "&:hover": { bgcolor: C.text }, "&.Mui-disabled": { bgcolor: C.muted, color: C.base } }}>
        {loading ? "Agents are working…" : "Analyze my site"}
      </Button>
      {loading && (
        <Box role="status">
          <LinearProgress sx={{ bgcolor: C.line, "& .MuiLinearProgress-bar": { bgcolor: C.cite } }} />
          <Typography sx={{ mt: 1, fontSize: 14, color: C.muted }}>This can take a few minutes. Keep this tab open.</Typography>
        </Box>
      )}
      {error && <Typography role="alert" sx={{ color: C.bad, fontSize: 14 }}>{error}</Typography>}
    </Box>
  );
}