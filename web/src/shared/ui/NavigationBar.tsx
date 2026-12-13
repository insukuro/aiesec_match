import { Link, NavLink } from "react-router-dom";
import type { ReactNode } from "react";
import { BRAND } from "../config/brand";

export interface NavItem {
  to: string;
  label: string;
  icon?: ReactNode;
}

export function NavigationBar({ items }: { items: NavItem[] }) {
  return (
    <header className="app-header">
      <Link to="/app" className="app-brand" aria-label="AIESEC Match, обзор">
        <img className="app-brand__logo" src={BRAND.logoUrl} alt="" width={742} height={115} />
        <strong>Match</strong>
      </Link>
      <nav className="ui-navbar" aria-label="Основная навигация">
        {items.map((it) => (
          <NavLink
            key={it.to}
            to={it.to}
            end={it.to === "/"}
            className={({ isActive }) => `ui-navbar__item ${isActive ? "ui-navbar__item--active" : ""}`}
          >
            {it.icon && <span className="ui-navbar__icon" aria-hidden>{it.icon}</span>}
            <span className="ui-navbar__label">{it.label}</span>
          </NavLink>
        ))}
      </nav>
    </header>
  );
}
