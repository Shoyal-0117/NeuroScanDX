import LogTable from "../components/LogTable.jsx";
import Page from "../components/Page.jsx";

export default function HistoryPage() {
  return (
    <Page title="Your history" intro="What you did on this site. Patient names and scans are never listed here.">
      <LogTable path="/history" />
    </Page>
  );
}
