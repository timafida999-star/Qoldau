import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Gift, Inbox, LogOut, Menu, MessageCircle, Plus, PlusCircle, ShieldAlert, User as UserIcon, X } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import { LanguageSwitcher } from "@/components/LanguageSwitcher";
import { NotificationBell } from "@/components/NotificationBell";
import { ThemeToggle } from "@/components/ThemeToggle";
import { useAuth } from "@/hooks/useAuth";
import { useUnreadChatsCount } from "@/hooks/useUnreadChats";

function CountBadge({ count }: { count: number }) {
  if (count <= 0) return null;
  return (
    <span
      aria-hidden="true"
      className="absolute -right-0.5 -top-0.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-destructive px-1 text-[10px] font-semibold text-destructive-foreground"
    >
      {count > 9 ? "9+" : count}
    </span>
  );
}

export function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const { t } = useTranslation();
  const [menuOpen, setMenuOpen] = useState(false);
  const unreadChats = useUnreadChatsCount(Boolean(user));
  const messagesLabel = unreadChats > 0 ? t("nav.messagesUnread", { count: unreadChats }) : t("nav.messages");

  // Whatever caused the route change (menu item, a link under the panel,
  // browser back), an open mobile menu must not survive it.
  useEffect(() => {
    setMenuOpen(false);
  }, [pathname]);

  function go(path: string) {
    setMenuOpen(false);
    navigate(path);
  }

  function handleLogout() {
    setMenuOpen(false);
    logout();
    navigate("/");
  }

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-background/80 backdrop-blur">
      <div className="container flex h-16 items-center justify-between">
        <Link to="/" className="flex items-center gap-2 text-lg font-semibold text-primary" onClick={() => setMenuOpen(false)}>
          <Gift className="h-6 w-6" />
          Qoldau
        </Link>

        {/* Desktop */}
        <div className="hidden items-center gap-2 lg:flex xl:gap-3">
          <Button size="sm" className="rounded-full px-5 font-semibold" onClick={() => navigate("/listings/new")}>
            <Plus className="mr-1.5 h-4 w-4" aria-hidden="true" />
            {t("nav.giveItem")}
          </Button>
          {user ? (
            <>
              <Button
                variant="ghost"
                size="sm"
                className="relative"
                aria-label={messagesLabel}
                title={t("nav.messages")}
                onClick={() => navigate("/chats")}
              >
                <MessageCircle className="h-4 w-4 xl:mr-2" aria-hidden="true" />
                <span className="hidden xl:inline">{t("nav.messages")}</span>
                <CountBadge count={unreadChats} />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                aria-label={t("nav.reservations")}
                title={t("nav.reservations")}
                onClick={() => navigate("/reservations")}
              >
                <Inbox className="h-4 w-4 xl:mr-2" aria-hidden="true" />
                <span className="hidden xl:inline">{t("nav.reservations")}</span>
              </Button>
              <Button
                variant="ghost"
                size="sm"
                className="max-w-[11rem]"
                title={user.full_name}
                onClick={() => navigate(`/profile/${user.id}`)}
              >
                <UserIcon className="mr-2 h-4 w-4 shrink-0" />
                <span className="truncate">{user.full_name}</span>
              </Button>
              {user.is_admin && (
                <Button
                  variant="ghost"
                  size="sm"
                  aria-label={t("nav.admin")}
                  title={t("nav.admin")}
                  onClick={() => navigate("/admin")}
                >
                  <ShieldAlert className="h-4 w-4 xl:mr-2" aria-hidden="true" />
                  <span className="hidden xl:inline">{t("nav.admin")}</span>
                </Button>
              )}
              <NotificationBell />
              <ThemeToggle />
              <LanguageSwitcher />
              <Button variant="outline" size="sm" onClick={handleLogout}>
                <LogOut className="mr-2 h-4 w-4" />
                {t("nav.logout")}
              </Button>
            </>
          ) : (
            <>
              <ThemeToggle />
              <LanguageSwitcher />
              <Button variant="ghost" size="sm" onClick={() => navigate("/login")}>
                {t("nav.login")}
              </Button>
              <Button variant="outline" size="sm" onClick={() => navigate("/register")}>
                {t("nav.signup")}
              </Button>
            </>
          )}
        </div>

        {/* Mobile: give-away, messages and the bell stay visible, everything else folds into the menu */}
        <div className="flex items-center gap-1 lg:hidden">
          <Button
            size="sm"
            className="h-9 gap-1 rounded-full px-3 font-semibold"
            onClick={() => go("/listings/new")}
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            <span className="sr-only min-[360px]:not-sr-only">{t("nav.giveShort")}</span>
          </Button>
          {user && (
            <Button
              variant="ghost"
              size="icon"
              className="relative h-9 w-9"
              aria-label={messagesLabel}
              onClick={() => go("/chats")}
            >
              <MessageCircle className="h-5 w-5" aria-hidden="true" />
              <CountBadge count={unreadChats} />
            </Button>
          )}
          {user && <NotificationBell />}
          <Button
            variant="ghost"
            size="icon"
            aria-label={t("nav.menu")}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((open) => !open)}
          >
            {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </Button>
        </div>
      </div>

      {menuOpen && (
        <div className="border-t border-border bg-background lg:hidden">
          <div className="container flex flex-col gap-1 py-3">
            {user ? (
              <>
                <Button variant="ghost" className="justify-start" onClick={() => go("/listings/new")}>
                  <PlusCircle className="mr-2 h-4 w-4" />
                  {t("nav.giveItem")}
                </Button>
                <Button variant="ghost" className="justify-start" onClick={() => go("/chats")}>
                  <MessageCircle className="mr-2 h-4 w-4" />
                  {t("nav.messages")}
                  {unreadChats > 0 && (
                    <span className="ml-auto rounded-full bg-destructive px-2 py-0.5 text-xs font-semibold text-destructive-foreground">
                      {unreadChats > 9 ? "9+" : unreadChats}
                    </span>
                  )}
                </Button>
                <Button variant="ghost" className="justify-start" onClick={() => go("/reservations")}>
                  <Inbox className="mr-2 h-4 w-4" />
                  {t("nav.reservations")}
                </Button>
                <Button variant="ghost" className="justify-start" onClick={() => go(`/profile/${user.id}`)}>
                  <UserIcon className="mr-2 h-4 w-4" />
                  {user.full_name}
                </Button>
                {user.is_admin && (
                  <Button variant="ghost" className="justify-start" onClick={() => go("/admin")}>
                    <ShieldAlert className="mr-2 h-4 w-4" />
                    {t("nav.admin")}
                  </Button>
                )}
                <div className="my-2 flex items-center gap-2 border-t border-border pt-3">
                  <ThemeToggle />
                  <LanguageSwitcher />
                </div>
                <Button variant="outline" className="justify-start" onClick={handleLogout}>
                  <LogOut className="mr-2 h-4 w-4" />
                  {t("nav.logout")}
                </Button>
              </>
            ) : (
              <>
                <div className="mb-2 flex items-center gap-2">
                  <ThemeToggle />
                  <LanguageSwitcher />
                </div>
                <Button variant="ghost" className="justify-start" onClick={() => go("/login")}>
                  {t("nav.login")}
                </Button>
                <Button variant="outline" className="justify-start" onClick={() => go("/register")}>
                  {t("nav.signup")}
                </Button>
              </>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
