"use client";

import React, { Suspense, use, useEffect, useState } from "react";
import UnifiedChatShell from "@/components/chat/UnifiedChatShell";
import { api } from "@/lib/api";

function inferSubjectFromChapterId(chapterId: string): string {
  const c = chapterId.toLowerCase();
  if (c.startsWith("hist")) return "history";
  if (c.startsWith("math")) return "mathematics";
  if (c.startsWith("geo")) return "geography";
  if (c.startsWith("science_1")) return "science_1";
  if (c.startsWith("science_2")) return "science_2";
  if (c.startsWith("hindi")) return "hindi";
  if (c.startsWith("marathi")) return "marathi";
  return "evs";
}

function ChapterChatInner({ params }: { params: Promise<{ chapterId: string }> }) {
  const { chapterId } = use(params);
  const [resolvedSubject, setResolvedSubject] = useState<string>(inferSubjectFromChapterId(chapterId));

  useEffect(() => {
    let active = true;
    api
      .getChapter(chapterId)
      .then((ch) => {
        if (active && ch?.subject_id) setResolvedSubject(ch.subject_id);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [chapterId]);

  return <UnifiedChatShell subjectId={resolvedSubject} chapterId={chapterId} />;
}

export default function ChapterChatPage({
  params,
}: {
  params: Promise<{ chapterId: string }>;
}) {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-slate-500">Loading chapter workspace...</div>}>
      <ChapterChatInner params={params} />
    </Suspense>
  );
}
