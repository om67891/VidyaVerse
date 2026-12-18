"use client";

import { useEffect, useState } from "react";
import {
  MessageSquare,
  Plus,
  PanelLeftClose,
  PanelLeftOpen,
  Trash2,
  Sparkles,
  BookOpen,
  Search,
  Pencil,
  Check,
  X,
  Download,
} from "lucide-react";
import { SinglePersonaAvatar } from "@/components/Avatar";

export interface SidebarConversationItem {
  conversation_id: string;
  title: string;
  persona_id: string;
  subject_id: string;
  chapter_id?: string | null;
  chat_scope: string;
  updated_at: string;
  message_count?: number;
}

interface ChatSidebarProps {
  conversations: SidebarConversationItem[];
  activeConversationId?: string;
  onSelectConversation: (conv: SidebarConversationItem) => void;
  onNewChat: () => void;
  onRenameConversation: (id: string, newTitle: string) => Promise<void> | void;
  onDeleteConversation: (id: string) => Promise<void> | void;
  onChangeGuide: () => void;
  onImportLegacy?: () => Promise<void> | void;
  hasLegacyThreads?: boolean;
  scopeTitle: string;
  scopeSubtitle: string;
  currentPersonaName: string;
  currentPersonaAvatar?: string;
  subjectId: string;
}

export default function ChatSidebar({
  conversations,
  activeConversationId,
  onSelectConversation,
  onNewChat,
  onRenameConversation,
  onDeleteConversation,
  onChangeGuide,
  onImportLegacy,
  hasLegacyThreads = false,
  scopeTitle,
  scopeSubtitle,
  currentPersonaName,
  currentPersonaAvatar,
  subjectId,
}: ChatSidebarProps) {
  const [collapsed, setCollapsed] = useState(false);

  useEffect(() => {
    const mq = window.matchMedia("(max-width: 767px)");
    const sync = () => setCollapsed(mq.matches);
    mq.addEventListener("change", sync);
    const raf = requestAnimationFrame(sync);
    return () => {
      cancelAnimationFrame(raf);
      mq.removeEventListener("change", sync);
    };
  }, []);
  const [search, setSearch] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const filtered = conversations.filter((c) =>
    !search.trim()
      ? true
      : c.title.toLowerCase().includes(search.toLowerCase()) ||
        c.persona_id.toLowerCase().includes(search.toLowerCase())
  );

  if (collapsed) {
    return (
      <div className="bg-slate-900 border-r border-slate-800 p-2 flex flex-col items-center justify-between z-30 transition-all w-14 flex-shrink-0">
        <div className="flex flex-col items-center gap-3 w-full">
          <button
            onClick={() => setCollapsed(false)}
            className="p-2.5 rounded-xl text-slate-400 hover:text-white hover:bg-slate-800 transition-colors cursor-pointer"
            title="Open conversation history"
          >
            <PanelLeftOpen size={18} />
          </button>
          <button
            onClick={onNewChat}
            className="p-2.5 rounded-xl bg-blue-600 text-white hover:bg-blue-500 transition-colors shadow-sm cursor-pointer"
            title="Start new chat"
          >
            <Plus size={18} />
          </button>
        </div>
        <div className="mb-2">
          <SinglePersonaAvatar src={currentPersonaAvatar} name={currentPersonaName} subjectId={subjectId} size={32} />
        </div>
      </div>
    );
  }

  return (
    <aside className="max-md:absolute max-md:inset-y-0 max-md:left-0 w-72 bg-slate-900 text-slate-100 border-r border-slate-800 flex flex-col flex-shrink-0 h-full z-30 select-none">
      {/* Header */}
      <div className="p-4 border-b border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-2 min-w-0">
          <BookOpen size={16} className="text-amber-400 flex-shrink-0" />
          <div className="min-w-0">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-400 truncate">
              {scopeTitle}
            </h2>
            <p className="text-xs font-medium text-slate-200 truncate">{scopeSubtitle}</p>
          </div>
        </div>
        <button
          onClick={() => setCollapsed(true)}
          className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors cursor-pointer"
          title="Collapse sidebar"
        >
          <PanelLeftClose size={16} />
        </button>
      </div>

      {/* New Chat & Guide Switch */}
      <div className="p-3 space-y-2 border-b border-slate-800/80">
        <button
          onClick={onNewChat}
          className="w-full flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold shadow-sm transition-all cursor-pointer"
        >
          <Plus size={16} />
          New Chat
        </button>

        <div className="flex items-center justify-between gap-2 px-2.5 py-2 rounded-xl bg-slate-800/80 border border-slate-700/60">
          <div className="flex items-center gap-2.5 min-w-0">
            <SinglePersonaAvatar src={currentPersonaAvatar} name={currentPersonaName} subjectId={subjectId} size={30} />
            <div className="min-w-0">
              <p className="text-[10px] uppercase font-bold tracking-wider text-amber-400">Active Guide</p>
              <p className="text-xs font-semibold text-white truncate">{currentPersonaName}</p>
            </div>
          </div>
          <button
            onClick={onChangeGuide}
            className="text-[11px] font-semibold px-2 py-1 rounded-lg bg-slate-700 hover:bg-slate-600 text-slate-200 transition-colors cursor-pointer shrink-0"
          >
            Switch
          </button>
        </div>

        {/* Search input */}
        <div className="relative">
          <Search size={13} className="text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search saved chats..."
            className="w-full pl-8 pr-2.5 py-1.5 rounded-lg bg-slate-800 border border-slate-700 text-xs text-slate-100 placeholder:text-slate-400 focus:outline-none focus:border-blue-500"
          />
        </div>

        {hasLegacyThreads && onImportLegacy && (
          <button
            onClick={() => onImportLegacy()}
            className="w-full flex items-center justify-center gap-1.5 py-1.5 px-2.5 rounded-lg bg-amber-900/40 hover:bg-amber-800/50 text-amber-200 border border-amber-700/50 text-[11px] font-semibold cursor-pointer"
          >
            <Download size={12} />
            Import Local Browser Chats
          </button>
        )}
      </div>

      {/* Scoped Conversation List */}
      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {filtered.length === 0 ? (
          <div className="p-4 text-center space-y-1.5">
            <Sparkles size={18} className="mx-auto text-slate-500" />
            <p className="text-xs text-slate-400">No saved conversations in this scope yet.</p>
          </div>
        ) : (
          filtered.map((conv) => {
            const isActive = conv.conversation_id === activeConversationId;
            const isEditing = editingId === conv.conversation_id;
            const isConfirmingDel = confirmDeleteId === conv.conversation_id;

            return (
              <div
                key={conv.conversation_id}
                className={`group rounded-xl px-2.5 py-2 transition-colors ${
                  isActive ? "bg-slate-800 text-white border border-slate-700" : "hover:bg-slate-800/60 text-slate-300"
                }`}
              >
                {isEditing ? (
                  <div className="flex items-center gap-1">
                    <input
                      value={editTitle}
                      onChange={(e) => setEditTitle(e.target.value)}
                      className="flex-1 bg-slate-900 border border-slate-600 rounded px-2 py-1 text-xs text-white"
                      autoFocus
                    />
                    <button
                      onClick={async () => {
                        if (editTitle.trim()) await onRenameConversation(conv.conversation_id, editTitle.trim());
                        setEditingId(null);
                      }}
                      className="p-1 text-emerald-400 hover:text-emerald-300 cursor-pointer"
                      title="Save title"
                    >
                      <Check size={14} />
                    </button>
                    <button
                      onClick={() => setEditingId(null)}
                      className="p-1 text-slate-400 hover:text-white cursor-pointer"
                      title="Cancel"
                    >
                      <X size={14} />
                    </button>
                  </div>
                ) : isConfirmingDel ? (
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="text-rose-300 font-medium">Delete chat?</span>
                    <div className="flex gap-1">
                      <button
                        onClick={async () => {
                          await onDeleteConversation(conv.conversation_id);
                          setConfirmDeleteId(null);
                        }}
                        className="px-2 py-0.5 rounded bg-rose-600 text-white font-semibold cursor-pointer"
                      >
                        Yes
                      </button>
                      <button
                        onClick={() => setConfirmDeleteId(null)}
                        className="px-2 py-0.5 rounded bg-slate-700 text-slate-200 cursor-pointer"
                      >
                        No
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="flex items-start justify-between gap-1.5">
                    <button
                      type="button"
                      onClick={() => onSelectConversation(conv)}
                      className="flex-1 text-left min-w-0 cursor-pointer"
                    >
                      <div className="flex items-center gap-1.5">
                        <MessageSquare size={13} className="text-slate-400 flex-shrink-0" />
                        <span className="text-xs font-medium truncate">{conv.title || "Study Session"}</span>
                      </div>
                      <div className="text-[10px] text-slate-400 mt-0.5 truncate pl-4">
                        {conv.persona_id} • {conv.chat_scope === "chapter" ? "Chapter" : "Subject-Wide"}
                      </div>
                    </button>
                    <div className="flex items-center gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity">
                      <button
                        onClick={() => {
                          setEditingId(conv.conversation_id);
                          setEditTitle(conv.title);
                        }}
                        className="p-1 text-slate-400 hover:text-white cursor-pointer"
                        title="Rename chat"
                      >
                        <Pencil size={12} />
                      </button>
                      <button
                        onClick={() => setConfirmDeleteId(conv.conversation_id)}
                        className="p-1 text-slate-400 hover:text-rose-400 cursor-pointer"
                        title="Delete chat"
                      >
                        <Trash2 size={12} />
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </aside>
  );
}
