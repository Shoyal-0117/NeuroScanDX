import { useCallback, useEffect, useRef, useState } from "react";
import { getMe, logOut } from "./api/client.js";
import Header from "./components/Header.jsx";
import { goTo, useRoute } from "./hooks/useRoute.js";
import { useScans } from "./hooks/useScans.js";
import AboutPage from "./pages/AboutPage.jsx";
import AdminPage from "./pages/AdminPage.jsx";
import AnalyzePage from "./pages/AnalyzePage.jsx";
import ClinicPage from "./pages/ClinicPage.jsx";
import HistoryPage from "./pages/HistoryPage.jsx";
import HomePage from "./pages/HomePage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import PatientPage from "./pages/PatientPage.jsx";
import PatientsPage from "./pages/PatientsPage.jsx";
import SignupPage from "./pages/SignupPage.jsx";
import WaitingPage from "./pages/WaitingPage.jsx";

const SITE_TITLE = document.title; // from index.html
const TITLES = {
  about: "About",
  signup: "Create an account",
  login: "Log in",
  waiting: "Waiting for approval",
  analyze: "Analyze",
  patients: "Patients",
  history: "History",
  clinic: "My clinic",
  admin: "Admin",
};

/** Menu entries for this account. The server checks every permission again. */
function getMenu(account) {
  const canAnalyze = account?.can_analyze;
  return [
    canAnalyze && ["analyze", "Analyze"],
    canAnalyze && account.role !== "student" && ["patients", "Patients"],
    canAnalyze && account.manages_clinic && ["clinic", "My clinic"],
    account && ["history", "History"],
    canAnalyze && account.role === "admin" && ["admin", "Admin"],
    ["about", "About"],
  ].filter(Boolean);
}

export default function App() {
  const route = useRoute();
  const [name, id] = route.split("/");
  const [account, setAccount] = useState(undefined); // undefined until the server has answered
  const main = useRef(null);
  const scans = useScans(() => setAccount(null));

  const refreshAccount = useCallback(async () => {
    try {
      setAccount(await getMe());
    } catch (error) {
      // 401 is the normal answer for a visitor. Without a reply, logging in shows the problem.
      setAccount((old) => (old && error.status !== 401 ? old : null));
      if (error.status !== 401) throw error;
    }
  }, []);

  useEffect(() => {
    refreshAccount().catch(() => {});
  }, [refreshAccount]);

  async function handleLogOut() {
    try {
      await logOut();
    } catch (error) {
      if (error.status !== 401) {
        window.alert(`You are still logged in. ${error.message}`);
        return;
      }
    }
    scans.clear();
    setAccount(null);
    goTo("home");
  }

  function handleLogIn(newAccount) {
    scans.clear(); // never show the scans of the person before
    setAccount(newAccount);
    goTo("analyze");
  }

  const menu = getMenu(account);
  const page = choosePage(name, account, menu);

  // The browser tab and its history name the page.
  useEffect(() => {
    document.title = TITLES[page] ? `${TITLES[page]} | NeuroScanDX` : SITE_TITLE;
  }, [page]);

  // Start each page at the top, and tell screen readers that it changed.
  const place = `${page}/${id ?? ""}`;
  const previous = useRef(place);
  useEffect(() => {
    if (previous.current === place) return;
    previous.current = place;
    window.scrollTo(0, 0);
    main.current?.focus({ preventScroll: true });
  }, [place]);

  const pages = {
    loading: () => null,
    home: () => <HomePage />,
    about: () => <AboutPage />,
    signup: () => <SignupPage onDone={handleLogIn} />,
    login: () => <LoginPage onDone={handleLogIn} />,
    waiting: () => <WaitingPage account={account} onRefresh={refreshAccount} />,
    analyze: () => {
      const canSave = account.role !== "student";
      const hasInbox = canSave && Boolean(account.clinic);
      return <AnalyzePage {...scans} canSave={canSave} hasInbox={hasInbox} />;
    },
    patients: () =>
      id ? <PatientPage key={id} id={id} /> : <PatientsPage clinic={account.clinic} />,
    history: () => <HistoryPage />,
    clinic: () => <ClinicPage />,
    admin: () => <AdminPage ownId={account.id} />,
  };
  return (
    <div className="flex min-h-dvh flex-col">
      <Header menu={menu} page={page} account={account} onLogOut={handleLogOut} />
      <main ref={main} tabIndex={-1} className="flex flex-1 flex-col outline-none">
        {pages[page]()}
      </main>
      <p className="bg-caution px-4 py-1.5 text-center text-base text-on-caution">
        Academic demo, not a diagnostic tool. Don't upload real patient data.
      </p>
      <footer className="flex flex-wrap justify-center gap-x-6 gap-y-1 bg-panel px-4 py-4 text-center text-base text-soft">
        <span>© 2026 NeuroScanDX</span>
        <span>
          Created by{" "}
          <a href="#/about" className="text-link">
            Shoyal Haldar and Ayaz Anwar
          </a>
        </span>
      </footer>
    </div>
  );
}

function choosePage(route, account, menu) {
  if (route === "about") return "about";
  if (account === undefined) return "loading";
  if (!account) return ["home", "signup"].includes(route) ? route : "login";
  if (menu.some(([name]) => name === route)) return route;
  return account.can_analyze ? "analyze" : "waiting";
}
