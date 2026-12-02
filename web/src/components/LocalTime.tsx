"use client";

import { useEffect, useState } from "react";

const fmt = (iso: string, tz?: string, withDate = true) =>
  new Intl.DateTimeFormat("en-AU", {
    timeZone: tz,
    weekday: withDate ? "short" : undefined,
    day: withDate ? "numeric" : undefined,
    month: withDate ? "short" : undefined,
    hour: "numeric",
    minute: "2-digit",
    timeZoneName: "short",
  }).format(new Date(iso));

/** Shows the time in the viewer's own timezone (server render uses Sydney time). */
export default function LocalTime({ iso, withDate = true }: { iso: string; withDate?: boolean }) {
  const [text, setText] = useState(() => fmt(iso, "Australia/Sydney", withDate));
  useEffect(() => setText(fmt(iso, undefined, withDate)), [iso, withDate]);
  return <time dateTime={iso} suppressHydrationWarning>{text}</time>;
}
