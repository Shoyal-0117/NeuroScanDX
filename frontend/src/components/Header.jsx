import { useTheme } from "../hooks/useTheme.js";
import { SiteIcon } from "./Logo.jsx";

export default function Header({ menu, page, account, onLogOut }) {
  const [theme, setTheme] = useTheme();
  const isLight = theme === "light";
  return (
    <header className="flex flex-wrap items-center bg-panel px-4 lg:px-6">
      <a href="#/home" className="mr-auto flex items-center gap-2 py-2 text-[19px] font-bold sm:text-[21px] lg:mr-7">
        <SiteIcon className="h-9 w-auto" />
        NeuroScanDX
      </a>
      <nav
        aria-label="Main"
        className="order-last -mx-2.5 flex w-[calc(100%+20px)] overflow-x-auto lg:order-none lg:mx-0 lg:w-auto"
      >
        {menu.map(([name, title]) => (
          <a
            key={name}
            href={`#/${name}`}
            aria-current={page === name ? "page" : undefined}
            aria-label={title}
            className="px-2.5 py-3 whitespace-nowrap text-soft -outline-offset-3 hover:text-ink aria-[current=page]:text-ink aria-[current=page]:shadow-[inset_0_-3px_var(--color-action)] lg:px-3.5 lg:py-4"
          >
            {/* The short name fits next to the others on a phone. */}
            {name === "about" ? (
              <>
                About<span className="max-lg:hidden"> the model</span>
              </>
            ) : (
              title
            )}
          </a>
        ))}
      </nav>
      <div className="flex items-center gap-2.5 sm:gap-4 lg:ml-auto">
        {account && <span className="text-soft max-lg:hidden">{account.name}</span>}
        {account ? (
          <button type="button" className="text-link" onClick={onLogOut}>
            Log out
          </button>
        ) : (
          <a href="#/login" className="text-link">
            Log in
          </a>
        )}
        <button
          type="button"
          role="switch"
          aria-checked={isLight}
          aria-label="Light mode"
          className="flex cursor-pointer items-center gap-2 py-2 text-soft"
          onClick={() => setTheme(isLight ? "dark" : "light")}
        >
          <span
            className={`h-6.5 w-11.5 rounded-full p-[3px] ${isLight ? "bg-action" : "bg-line"}`}
          >
            <span
              className={`block size-5 rounded-full transition-transform motion-reduce:transition-none ${isLight ? "translate-x-5 bg-white" : "bg-ink"}`}
            />
          </span>
          <span>
            Light<span className="max-sm:hidden"> mode</span>
          </span>
        </button>
      </div>
    </header>
  );
}
