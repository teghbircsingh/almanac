import { BookOpen, Building2, Calculator, ChartPie, Compass, House, Landmark, Menu, Scale, Settings as Gear, SlidersHorizontal, Waypoints, X } from "lucide-react";
import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { Link, NavLink, Route, Routes, useLocation } from "react-router";
import { Loading, Page } from "./components/ui";
import { Companies } from "./pages/Companies";
import { Company } from "./pages/Company";
import { Compare } from "./pages/Compare";
import { Design } from "./pages/Design";
import { Home } from "./pages/Home";
import { Portfolio } from "./pages/Portfolio";
import { Research } from "./pages/Research";
import { Settings } from "./pages/Settings";
import { Tools } from "./pages/Tools";
import { Upcoming, upcoming } from "./pages/Upcoming";

// Loaded only when opened, because the map library is large.
const Connections = lazy(() => import("./pages/Connections").then((m) => ({ default: m.Connections })));

const nav = [
  ["/", "Home", House],
  ["/companies", "Companies", Building2],
  ["/connections", "Connections", Waypoints],
  ["/compare", "Compare", Scale],
  ["/discover", "Discover", Compass],
  ["/portfolio", "Portfolio", ChartPie],
  ["/markets", "Markets", Landmark],
  ["/options", "Options", SlidersHorizontal],
  ["/research", "Research", BookOpen],
  ["/tools", "Tools", Calculator],
] as const;

function Item({ to, label, icon: Icon }: { to: string; label: string; icon: typeof House }) {
  return (
    <NavLink
      to={to}
      end={to === "/"}
      className={({ isActive }) =>
        `flex min-h-11 items-center gap-3 rounded-xl px-3 transition-colors ${
          isActive ? "bg-card font-medium text-ink" : "text-muted hover:text-ink"
        }`
      }
    >
      <Icon size={18} strokeWidth={1.75} aria-hidden />
      {label}
    </NavLink>
  );
}

export function App() {
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const { pathname } = useLocation();
  useEffect(() => setOpen(false), [pathname]);

  return (
    <div className="min-h-screen md:grid md:grid-cols-[232px_1fr]">
      <a
        href="#main"
        className="sr-only z-10 rounded-full bg-accent px-5 py-3 text-card focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>
      <header
        className="border-b border-line bg-ivory p-4 md:sticky md:top-0 md:flex md:h-screen md:flex-col md:overflow-y-auto md:border-b-0 md:border-r md:px-4 md:py-7"
        onKeyDown={(event) => {
          if (event.key === "Escape" && open) {
            setOpen(false);
            toggle.current?.focus();
          }
        }}
      >
        <div className="flex items-center justify-between md:mb-8 md:px-3">
          <Link to="/" className="font-serif text-2xl font-medium tracking-tight">
            Almanac
          </Link>
          <button
            ref={toggle}
            type="button"
            className="grid size-11 place-items-center md:hidden"
            aria-expanded={open}
            aria-controls="navigation"
            aria-label={open ? "Close menu" : "Open menu"}
            onClick={() => setOpen(!open)}
          >
            {open ? <X size={22} aria-hidden /> : <Menu size={22} aria-hidden />}
          </button>
        </div>
        <nav
          id="navigation"
          aria-label="Main"
          className={`${open ? "mt-3 flex" : "hidden"} flex-col gap-1 md:flex md:flex-1`}
        >
          {nav.map(([to, label, icon]) => (
            <Item key={to} to={to} label={label} icon={icon} />
          ))}
          <div className="md:mt-auto">
            <Item to="/settings" label="Settings" icon={Gear} />
          </div>
        </nav>
      </header>
      <main id="main" tabIndex={-1} className="min-w-0 px-5 py-10 outline-none sm:px-10 lg:px-16 lg:py-14">
        <Routes>
          <Route path="/" element={<Home />} />
          {Object.entries(upcoming).map(([path, section]) => (
            <Route key={path} path={path} element={<Upcoming key={path} section={section} />} />
          ))}
          <Route path="/companies" element={<Companies />} />
          <Route path="/companies/:id" element={<Company />} />
          <Route path="/portfolio" element={<Portfolio />} />
          <Route path="/portfolio/:id" element={<Portfolio />} />
          <Route path="/research" element={<Research />} />
          <Route path="/research/theses/:id" element={<Research />} />
          <Route path="/research/decisions/:entry" element={<Research />} />
          <Route path="/compare" element={<Compare />} />
          <Route
            path="/connections"
            element={
              <Suspense fallback={<Loading label="Opening the map…" />}>
                <Connections />
              </Suspense>
            }
          />
          <Route path="/tools" element={<Tools />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/design" element={<Design />} />
          <Route
            path="*"
            element={
              <Page title="Page not found" intro="That address doesn't match anything in Almanac.">
                <Link to="/" className="underline underline-offset-4">
                  Go to Home
                </Link>
              </Page>
            }
          />
        </Routes>
      </main>
    </div>
  );
}
