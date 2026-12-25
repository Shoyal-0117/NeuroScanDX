import LogTable from "../components/LogTable.jsx";
import Page from "../components/Page.jsx";

export default function HistoryPage() {
  return (
    <Page title="Your history" intro="Only results are kept, never the scans.">
      <LogTable path="/history" />
    </Page>
  );
}
