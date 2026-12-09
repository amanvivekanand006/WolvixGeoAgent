import { useState } from "react";
import { Box, Chip, CircularProgress, Container, Link, Tab, Tabs, Typography } from "@mui/material";
import { C, DISPLAY, BODY } from "./theme";

const TONE = { pass: C.cite, warning: C.warn, fail: C.bad, info: C.muted, critical: C.bad, high: C.warn, medium: C.accent, low: C.muted };
const safe = (url) => (/^https?:\/\//i.test(url || "") ? url : undefined);
const plain = (s = "") => s.replace(/\*\*/g, "").replace(/\(?\[([^\]]+)\]\([^)]*\)\)?/g, "($1)");
const two = { display: "grid", gridTemplateColumns: { xs: "minmax(0,1fr)", md: "repeat(2,minmax(0,1fr))" }, gap: 2 };

const Card = ({ title, children }) => (
  <Box sx={{ p: 3, borderRadius: 4, border: `1px solid ${C.line}`, bgcolor: "rgba(184,135,255,0.06)", overflowWrap: "anywhere" }}>
    {title && <Typography component="h3" sx={{ fontFamily: DISPLAY, fontSize: 17, mb: 1.5 }}>{title}</Typography>}
    {children}
  </Box>
);
const Text = ({ children, color = C.muted }) => <Typography sx={{ fontFamily: BODY, fontSize: 14, lineHeight: 1.7, color, mb: 0.75 }}>{children}</Typography>;
const List = ({ items = [] }) => <Box component="ul" sx={{ m: 0, pl: 2.5 }}>{items.map((t, i) => <li key={i}><Text>{t}</Text></li>)}</Box>;
const Tag = ({ value }) => <Chip size="small" label={value} sx={{ color: TONE[value] || C.muted, border: "1px solid currentColor", bgcolor: "transparent", textTransform: "capitalize", mr: 1 }} />;
const More = ({ summary, children }) => (
  <Box component="details" sx={{ mt: 1 }}>
    <Box component="summary" sx={{ cursor: "pointer", color: C.accent, fontSize: 14, mb: 1 }}>{summary}</Box>
    {children}
  </Box>
);

function Score({ label, value, grade, note }) {
  return (
    <Card>
      <Box sx={{ position: "relative", width: 72, height: 72, mb: 1.5 }}>
        <CircularProgress variant="determinate" value={value ?? 0} size={72} sx={{ color: C.accent }} />
        <Box sx={{ position: "absolute", inset: 0, display: "grid", placeItems: "center", fontFamily: DISPLAY, fontSize: 20 }}>{value ?? "–"}</Box>
      </Box>
      <Text color={C.text}>{label}{grade ? ` · Grade ${grade}` : ""}</Text>
      <Text>{note}</Text>
    </Card>
  );
}

export default function AnalysisReport({ data }) {
  const [tab, setTab] = useState(0);
  const { report = {}, agent_results: r = {} } = data;
  const judge = r.judge?.ai_judge?.page;
  const prompts = r.answers?.prompts || [];
  const seen = prompts.filter((p) => p.mentioned_rate > 0 || p.cited_rate > 0).length;
  const google = r.visibility || [];
  const checks = [...(r.audit?.checks || []), ...(r.readiness?.checks || [])];

  const panels = [
    ["Action plan", <>
      {report.recommendations?.map((x) => (
        <Card key={x.title}>
          <Tag value={x.priority} />
          <Typography component="h3" sx={{ fontFamily: DISPLAY, fontSize: 17, my: 1 }}>{x.title}</Typography>
          <Text>{x.why_it_matters}</Text>
          <Text color={C.text}><b>What to do:</b> {x.suggested_action}</Text>
          <More summary="See the evidence"><List items={x.evidence} /></More>
        </Card>
      ))}
      <Card title="Next steps"><List items={report.next_steps} /></Card>
    </>],
    ["Site checks", <Card title="Technical and content checks">
      {checks.map((c) => (
        <Box key={c.id} sx={{ py: 1.5, borderTop: `1px solid ${C.line}` }}>
          <Tag value={c.status} /><b>{c.name}</b>
          <Text>{c.message}</Text>
          {c.status !== "pass" && c.recommendation && <Text color={C.text}>Fix: {c.recommendation}</Text>}
        </Box>
      ))}
    </Card>],
    ["AI answers", <>
      <Text>Whether the AI model mentioned or cited you. {r.answers?.caveats?.join(" ")}</Text>
      {!prompts.length && <Text>No AI answer results were returned.</Text>}
      {prompts.map((p) => (
        <Card key={p.prompt} title={p.prompt}>
          <Text color={p.cited_rate || p.mentioned_rate ? C.cite : C.bad}>{p.cited_rate ? "You were cited" : p.mentioned_rate ? "You were mentioned" : p.runs_ok ? "You did not appear" : "No successful run"}</Text>
          <Text>Sites cited: {p.top_cited?.map((s) => s.domain).join(", ") || "none"}</Text>
          <More summary="Read the sample AI answer"><Box sx={{ whiteSpace: "pre-wrap" }}><Text>{plain(p.sample_answer)}</Text></Box></More>
        </Card>
      ))}
    </>],
    ["Google", <>
      {!google.length && <Text>No search results were returned.</Text>}
      {google.map((g) => (
        <Card key={g.search_query} title={g.search_query}>
          <Text color={g.found_in_top_10 ? C.cite : C.bad}>{g.found_in_top_10 ? `You rank at position ${g.position}` : `Not found in the ${g.results_checked} results checked`}</Text>
          {g.organic_results?.map((o) => (
            <Text key={o.url}>{o.position}. <Link href={safe(o.url)} target="_blank" rel="noopener noreferrer" sx={{ color: C.accent }}>{o.title}</Link></Text>
          ))}
        </Card>
      ))}
    </>],
    ["Competitors", <>
      {!r.competitors?.length && <Text>No competitor results were returned.</Text>}
      {r.competitors?.map((c) => (
        <Card key={c.prompt} title={c.prompt}>
          <Box sx={{ overflowX: "auto", mb: 2 }}>
            <Box component="table" sx={{ width: "100%", minWidth: 420, borderCollapse: "collapse", fontSize: 14, "& td, & th": { p: 1, textAlign: "left", borderBottom: `1px solid ${C.line}` } }}>
              <thead><tr><th>Site</th><th>On-page score</th><th>Words</th><th>FAQs</th></tr></thead>
              <tbody>
                {[c.you, ...(c.competitors || [])].filter(Boolean).map((s, i) => (
                  <tr key={s.url}><td>{s.domain}{i === 0 && c.you ? " (you)" : ""}</td><td>{s.onpage_score ?? "–"}</td><td>{s.words ?? "–"}</td><td>{s.faq_questions ?? "–"}</td></tr>
                ))}
              </tbody>
            </Box>
          </Box>
          <List items={c.takeaways} />
        </Card>
      ))}
    </>],
    ["Content", <>
      {judge?.what_it_is && <Card title="How AI understands your page"><Text>{judge.what_it_is}</Text><Text>{judge.summary}</Text></Card>}
      {!judge && <Text>No content review was returned.</Text>}
      {judge?.unclear_sentences?.map((s) => (
        <Card key={s.sentence}>
          <Text>Now ({s.problem}): {s.sentence}</Text>
          <Text color={C.cite}>Suggested: {s.rewrite}</Text>
        </Card>
      ))}
    </>],
  ];

  return (
    <Box component="section" id="report" sx={{ bgcolor: C.base, color: C.text, py: 8, fontFamily: BODY }}>
      <Container maxWidth="lg" sx={{ display: "grid", gridTemplateColumns: "minmax(0,1fr)", gap: 2 }}>
        <Typography component="h2" sx={{ fontFamily: DISPLAY, fontSize: { xs: 28, md: 38 } }}>Your GEO report</Typography>
        <Text>{data.url}</Text>
        <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr 1fr", md: "repeat(5,1fr)" }, gap: 2 }}>
          <Score label="On-page SEO" value={r.audit?.summary?.overall_score} grade={r.audit?.summary?.grade} note="Page basics, out of 100" />
          <Score label="AI readiness" value={r.readiness?.summary?.overall_score} grade={r.readiness?.summary?.grade} note="Crawler access, out of 100" />
          <Score label="Clarity" value={judge?.clarity_score} note="AI’s reading, out of 100" />
          <Score label="AI visibility" value={prompts.length ? Math.round((seen / prompts.length) * 100) : undefined} note={`In ${seen} of ${prompts.length} AI questions (%)`} />
          <Score label="Google top 10" value={google.length ? Math.round((google.filter((g) => g.found_in_top_10).length / google.length) * 100) : undefined} note="Share of your searches (%)" />
        </Box>
        <Card title="Summary"><Text>{report.overall_assessment}</Text></Card>
        <Box sx={two}>
          <Card title="Working well"><List items={report.strengths} /></Card>
          <Card title="Needs attention"><List items={report.critical_issues} /></Card>
        </Box>
        <Tabs value={tab} onChange={(_, v) => setTab(v)} variant="scrollable" allowScrollButtonsMobile sx={{ "& .MuiTab-root": { color: C.muted, textTransform: "none" }, "& .Mui-selected": { color: `${C.text} !important` }, "& .MuiTabs-indicator": { bgcolor: C.accent } }}>
          {panels.map(([label]) => <Tab key={label} label={label} />)}
        </Tabs>
        <Box key={tab} sx={{ display: "grid", gridTemplateColumns: "minmax(0,1fr)", gap: 2 }}>{panels[tab][1]}</Box>
        <More summary="Limitations of this report"><List items={report.limitations} /></More>
        <Text>Suggestions are AI-generated. Check every claim, price and offer before adding it to your site.</Text>
      </Container>
    </Box>
  );
}