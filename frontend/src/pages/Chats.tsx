import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { MessageCircle } from "lucide-react";
import { useTranslation } from "react-i18next";

import { API_BASE_URL } from "@/api/client";
import { fetchChats } from "@/api/chat";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useAuth } from "@/hooks/useAuth";
import { cn } from "@/lib/utils";
import type { ChatSummary } from "@/types";
import { timeAgo } from "@/utils/time";

const POLL_INTERVAL_MS = 20000;

function ChatPreviewImage({ chat }: { chat: ChatSummary }) {
  const person = chat.other_participant;
  return (
    <div className="flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-secondary text-base font-semibold text-muted-foreground">
      {chat.listing_image_url ? (
        <img src={`${API_BASE_URL}${chat.listing_image_url}`} alt="" className="h-full w-full object-cover" loading="lazy" />
      ) : person.avatar_url ? (
        <img src={`${API_BASE_URL}${person.avatar_url}`} alt="" className="h-full w-full object-cover" loading="lazy" />
      ) : (
        person.full_name.charAt(0).toUpperCase()
      )}
    </div>
  );
}

export default function ChatsPage() {
  const { user } = useAuth();
  const { t, i18n } = useTranslation();
  const [chats, setChats] = useState<ChatSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);

  const load = useCallback(async (silent: boolean) => {
    if (!silent) {
      setLoading(true);
      setFailed(false);
    }
    try {
      setChats(await fetchChats());
      setFailed(false);
    } catch {
      if (!silent) setFailed(true);
    } finally {
      if (!silent) setLoading(false);
    }
  }, []);

  useEffect(() => {
    load(false);
    const refresh = () => {
      if (document.visibilityState === "visible") load(true);
    };
    const timer = setInterval(refresh, POLL_INTERVAL_MS);
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [load]);

  return (
    <div className="container max-w-2xl py-8">
      <h1 className="mb-6 text-2xl font-semibold tracking-tight">{t("chats.title")}</h1>

      {loading ? (
        <Card className="divide-y divide-border" aria-busy="true">
          {[0, 1, 2].map((row) => (
            <div key={row} className="flex items-center gap-3 p-4">
              <div className="h-12 w-12 shrink-0 animate-pulse rounded-xl bg-secondary" />
              <div className="flex-1 space-y-2">
                <div className="h-4 w-1/3 animate-pulse rounded bg-secondary" />
                <div className="h-3 w-2/3 animate-pulse rounded bg-secondary" />
              </div>
            </div>
          ))}
          <span className="sr-only">{t("common.loading")}</span>
        </Card>
      ) : failed ? (
        <div className="flex flex-col items-center gap-4 py-16 text-center">
          <p className="text-muted-foreground" role="alert">
            {t("chats.loadError")}
          </p>
          <Button variant="outline" onClick={() => load(false)}>
            {t("common.retry")}
          </Button>
        </div>
      ) : chats.length === 0 ? (
        <div className="flex flex-col items-center gap-3 py-16 text-center">
          <MessageCircle className="h-10 w-10 text-muted-foreground" aria-hidden="true" />
          <p className="font-medium">{t("chats.emptyTitle")}</p>
          <p className="max-w-sm text-sm text-muted-foreground">{t("chats.emptyHint")}</p>
          <Link to="/" className={cn(buttonVariants({ variant: "outline" }), "mt-2")}>
            {t("chats.browse")}
          </Link>
        </div>
      ) : (
        <Card className="divide-y divide-border overflow-hidden">
          {chats.map((chat) => {
            const last = chat.last_message;
            const isMine = last?.sender_id === user?.id;
            const preview = last
              ? isMine
                ? t("chats.youWrote", { text: last.content })
                : last.content
              : t("chats.noMessages");

            return (
              <Link
                key={chat.id}
                to={`/chats/${chat.id}`}
                className="flex items-center gap-3 p-4 transition-colors hover:bg-secondary/60 focus-visible:bg-secondary/60 focus-visible:outline-none"
              >
                <ChatPreviewImage chat={chat} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-baseline justify-between gap-2">
                    <span className={cn("truncate", chat.has_unread ? "font-semibold" : "font-medium")}>
                      {chat.other_participant.full_name}
                    </span>
                    <span className="shrink-0 text-xs text-muted-foreground">
                      {timeAgo(last?.created_at ?? chat.created_at, i18n.language)}
                    </span>
                  </div>
                  <p className="truncate text-xs text-muted-foreground">{chat.listing_title}</p>
                  <div className="mt-0.5 flex items-center gap-2">
                    <p
                      className={cn(
                        "min-w-0 flex-1 truncate text-sm",
                        chat.has_unread ? "font-medium text-foreground" : "text-muted-foreground",
                        !last && "italic"
                      )}
                    >
                      {preview}
                    </p>
                    {chat.has_unread && (
                      <span className="flex h-5 min-w-5 shrink-0 items-center justify-center rounded-full bg-primary px-1.5 text-[11px] font-semibold text-primary-foreground">
                        <span className="sr-only">{t("chats.unread")}: </span>
                        {chat.unread_count > 99 ? "99+" : chat.unread_count}
                      </span>
                    )}
                  </div>
                </div>
              </Link>
            );
          })}
        </Card>
      )}
    </div>
  );
}
