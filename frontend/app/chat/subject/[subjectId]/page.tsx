"use client";

import React, { Suspense, use } from "react";
import UnifiedChatShell from "@/components/chat/UnifiedChatShell";

function SubjectChatInner({ params }: { params: Promise<{ subjectId: string }> }) {
  const { subjectId } = use(params);
  return <UnifiedChatShell subjectId={subjectId} chapterId={null} />;
}

export default function SubjectChatPage({
  params,
}: {
  params: Promise<{ subjectId: string }>;
}) {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-slate-500">Loading study workspace...</div>}>
      <SubjectChatInner params={params} />
    </Suspense>
  );
}
