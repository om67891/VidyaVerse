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
  onImportLegacy?: () => Promise<void> | void;
  hasLegacyThreads?: boolean;
  scopeTitle: string;
  scopeSubtitle: string;
}

export default function ChatSidebar({
  conversations,
  activeConversationId,
  onSelectConversation,
  onNewChat,
  onRenameConversation,
  onDeleteConversation,
  onImportLegacy,
  hasLegacyThreads = false,
  scopeTitle,
  scopeSubtitle,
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
      <div className="bg-[#F6F0E4] border-r border-[#E7DEC8] p-2 flex flex-col items-center justify-start gap-3 z-30 w-14 flex-shrink-0">
        <button
          onClick={() => setCollapsed(false)}
          className="p-2.5 rounded-xl text-[#5C4A33] hover:text-[#2A2118] hover:bg-[#EFE6D5] transition-colors cursor-pointer"
          title="Open conversation history"
        >
          <PanelLeftOpen size={18} />
        </button>
        <button
          onClick={onNewChat}
          className="p-2.5 rounded-xl bg-[#B45309] text-white hover:bg-[#92400E] transition-colors shadow-xs cursor-pointer"
          title="Start new chat"
        >
          <Plus size={18} />
        </button>
      </div>
    );
  }

  return (
    <aside className="max-md:absolute max-md:inset-y-0 max-md:left-0 w-72 bg-[#F6F0E4] text-[#2A2118] border-r border-[#E7DEC8] flex flex-col flex-shrink-0 h-full z-30 select-none">
      {/* Header */}
      <div className="p-4 border-b border-[#E7DEC8] flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <BookOpen size={16} className="text-[#B45309] flex-shrink-0" />
          <div className="min-w-0">
            <h2 className="text-[11px] font-extrabold uppercase tracking-wider text-[#8B7862] truncate">
              {scopeTitle}
            </h2>
            <p className="text-xs font-bold text-[#2A2118] truncate">{scopeSubtitle}</p>
          </div>
        </div>
        <button
          onClick={() => setCollapsed(true)}
          className="p-1.5 rounded-lg text-[#6E5F4E] hover:text-[#2A2118] hover:bg-[#EFE6D5] transition-colors cursor-pointer"
          title="Collapse sidebar"
        >
          <PanelLeftClose size={16} />
        </button>
      </div>

      {/* New Chat & Search */}
      <div className="p-3 space-y-2.5 border-b border-[#E7DEC8]">
        <button
          onClick={onNewChat}
          className="w-full flex items-center justify-center gap-2 py-2.5 px-3 rounded-xl bg-[#B45309] hover:bg-[#92400E] text-white text-sm font-bold shadow-xs transition-colors cursor-pointer"
        >
          <Plus size={16} />
          New Chat
        </button>

        <div className="relative">
          <Search size={13} className="text-[#8B7862] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search saved chats..."
            className="w-full pl-8 pr-2.5 py-2 rounded-xl bg-[#FFFDF9] border border-[#DDD2BC] text-xs text-[#2A2118] placeholder:text-[#9A8A75] focus:outline-none focus:ring-2 focus:ring-[#B45309]/25 focus:border-[#B45309]"
          />
        </div>

        {hasLegacyThreads && onImportLegacy && (
          <button
            onClick={() => onImportLegacy()}
            className="w-full flex items-center justify-center gap-1.5 py-1.5 px-2.5 rounded-xl bg-[#FEF3C7] hover:bg-[#FDE68A] text-[#92400E] border border-[#FCD34D] text-[11px] font-bold cursor-pointer"
          >
            <Download size={12} />
            Import Previous Chats
          </button>
        )}
      </div>

      {/* Scoped Conversation List */}
      <div className="flex-1 overflow-y-auto p-2.5 space-y-1.5">
        {filtered.length === 0 ? (
          <div className="p-5 text-center space-y-1.5">
            <Sparkles size={18} className="mx-auto text-[#B45309]/60" />
            <p className="text-xs text-[#7D6C58]">No saved chats yet.</p>
          </div>
        ) : (
          filtered.map((conv) => {
            const isActive = conv.conversation_id === activeConversationId;
            const isEditing = editingId === conv.conversation_id;
            const isConfirmingDel = confirmDeleteId === conv.conversation_id;

            return (
              <div
                key={conv.conversation_id}
                className={`group rounded-xl px-3 py-2.5 transition-colors border ${
                  isActive
                    ? "bg-[#FFFDF9] text-[#2A2118] border-[#D97706] shadow-2xs"
                    : "border-transparent hover:bg-[#EFE6D5]/80 text-[#5C4A33]"
                }`}
              >
                {isEditing ? (
                  <div className="flex items-center gap-1">
                    <input
                      value={editTitle}
                      onChange={(e) => setEditTitle(e.target.value)}
                      className="flex-1 bg-[#FFFDF9] border border-[#DDD2BC] rounded-lg px-2 py-1 text-xs text-[#2A2118]"
                      autoFocus
                    />
                    <button
                      onClick={async () => {
                        if (editTitle.trim()) await onRenameConversation(conv.conversation_id, editTitle.trim());
                        setEditingId(null);
                      }}
                      className="p-1 text-[#047857] hover:bg-[#ECFDF5] rounded cursor-pointer"
                      title="Save title"
                    >
                      <Check size={14} />
                    </button>
                    <button
                      onClick={() => setEditingId(null)}
                      className="p-1 text-[#6E5F4E] hover:bg-[#EFE6D5] rounded cursor-pointer"
                      title="Cancel"
                    >
                      <X size={14} />
                    </button>
                  </div>
                ) : isConfirmingDel ? (
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="text-[#991B1B] font-semibold">Delete chat?</span>
                    <div className="flex gap-1">
                      <button
                        onClick={async () => {
                          await onDeleteConversation(conv.conversation_id);
                          setConfirmDeleteId(null);
                        }}
                        className="px-2 py-0.5 rounded-lg bg-[#B91C1C] text-white font-bold cursor-pointer"
                      >
                        Yes
                      </button>
                      <button
                        onClick={() => setConfirmDeleteId(null)}
                        className="px-2 py-0.5 rounded-lg bg-[#EFE6D5] text-[#2A2118] cursor-pointer"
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
                        <MessageSquare size={13} className={isActive ? "text-[#B45309] shrink-0" : "text-[#8B7862] shrink-0"} />
                        <span className="text-xs font-semibold truncate">{conv.title || "Study Session"}</span>
                      </div>
                      <div className="text-[10px] text-[#8B7862] mt-0.5 truncate pl-4">
                        {conv.chat_scope === "chapter" ? "Chapter chat" : "Subject chat"}
                      </div>
                    </button>
                    <div className="flex items-center gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity">
                      <button
                        onClick={() => {
                          setEditingId(conv.conversation_id);
                          setEditTitle(conv.title);
                        }}
                        className="p-1 text-[#7D6C58] hover:text-[#2A2118] cursor-pointer"
                        title="Rename chat"
                      >
                        <Pencil size={12} />
                      </button>
                      <button
                        onClick={() => setConfirmDeleteId(conv.conversation_id)}
                        className="p-1 text-[#7D6C58] hover:text-[#B91C1C] cursor-pointer"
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
