import { create } from "zustand";
import { devtools, persist } from "zustand/middleware";
import type {
  Citation,
  ContextGraph,
  Firm,
  PendingInvite,
  QueryType,
  ResearchQuery,
  ResearchResult,
  SavedCitation,
  TeamMember,
  User,
  UserRole,
} from "@/lib/types";

// ---------------------------------------------------------------------------
// Research store — active query, streaming state, result, context graph
// ---------------------------------------------------------------------------

interface ResearchState {
  activeQuery: ResearchQuery | null;
  history: ResearchQuery[];
  result: ResearchResult | null;
  contextGraph: ContextGraph | null;
  resultsByQueryId: Record<string, ResearchResult>;
  graphsByQueryId: Record<string, ContextGraph>;
  isStreaming: boolean;
  streamedAnswer: string;
  selectedCitationId: string | null;
  setActiveQuery: (query: ResearchQuery | null) => void;
  addToHistory: (query: ResearchQuery) => void;
  setResult: (result: ResearchResult | null) => void;
  setContextGraph: (graph: ContextGraph | null) => void;
  completeQuery: (query: ResearchQuery, result: ResearchResult, graph: ContextGraph) => void;
  loadFromHistory: (queryId: string) => void;
  removeFromHistory: (queryIds: string[]) => void;
  appendStreamedAnswer: (chunk: string) => void;
  resetStreamedAnswer: () => void;
  setIsStreaming: (isStreaming: boolean) => void;
  setSelectedCitationId: (citationId: string | null) => void;
  reset: () => void;
}

const researchInitialState = {
  activeQuery: null,
  history: [],
  result: null,
  contextGraph: null,
  resultsByQueryId: {},
  graphsByQueryId: {},
  isStreaming: false,
  streamedAnswer: "",
  selectedCitationId: null,
} satisfies Partial<ResearchState>;

export const useResearchStore = create<ResearchState>()(
  devtools(
    persist(
      (set, get) => ({
        ...researchInitialState,
        setActiveQuery: (query) => set({ activeQuery: query }, false, "research/setActiveQuery"),
        addToHistory: (query) =>
          set(
            (state) => ({ history: [query, ...state.history] }),
            false,
            "research/addToHistory"
          ),
        setResult: (result) => set({ result }, false, "research/setResult"),
        setContextGraph: (contextGraph) =>
          set({ contextGraph }, false, "research/setContextGraph"),
        completeQuery: (query, result, graph) =>
          set(
            (state) => ({
              activeQuery: query,
              result,
              contextGraph: graph,
              history: [query, ...state.history.filter((q) => q.id !== query.id)],
              resultsByQueryId: { ...state.resultsByQueryId, [query.id]: result },
              graphsByQueryId: { ...state.graphsByQueryId, [query.id]: graph },
            }),
            false,
            "research/completeQuery"
          ),
        loadFromHistory: (queryId) => {
          const state = get();
          const query = state.history.find((q) => q.id === queryId);
          if (!query) return;
          set(
            {
              activeQuery: query,
              result: state.resultsByQueryId[queryId] ?? null,
              contextGraph: state.graphsByQueryId[queryId] ?? null,
              isStreaming: false,
              streamedAnswer: state.resultsByQueryId[queryId]?.answer ?? "",
            },
            false,
            "research/loadFromHistory"
          );
        },
        removeFromHistory: (queryIds) =>
          set(
            (state) => {
              const idSet = new Set(queryIds);
              const resultsByQueryId = { ...state.resultsByQueryId };
              const graphsByQueryId = { ...state.graphsByQueryId };
              queryIds.forEach((id) => {
                delete resultsByQueryId[id];
                delete graphsByQueryId[id];
              });
              return {
                history: state.history.filter((q) => !idSet.has(q.id)),
                resultsByQueryId,
                graphsByQueryId,
                activeQuery: idSet.has(state.activeQuery?.id ?? "") ? null : state.activeQuery,
              };
            },
            false,
            "research/removeFromHistory"
          ),
        appendStreamedAnswer: (chunk) =>
          set(
            (state) => ({ streamedAnswer: state.streamedAnswer + chunk }),
            false,
            "research/appendStreamedAnswer"
          ),
        resetStreamedAnswer: () =>
          set({ streamedAnswer: "" }, false, "research/resetStreamedAnswer"),
        setIsStreaming: (isStreaming) =>
          set({ isStreaming }, false, "research/setIsStreaming"),
        setSelectedCitationId: (selectedCitationId) =>
          set({ selectedCitationId }, false, "research/setSelectedCitationId"),
        reset: () => set(researchInitialState, false, "research/reset"),
      }),
      {
        name: "vakeel-research-history",
        partialize: (state) => ({
          history: state.history,
          resultsByQueryId: state.resultsByQueryId,
          graphsByQueryId: state.graphsByQueryId,
        }),
      }
    ),
    { name: "vakeel/research" }
  )
);

// ---------------------------------------------------------------------------
// Citations store — saved research folder, persisted to localStorage
// ---------------------------------------------------------------------------

interface CitationsState {
  saved: SavedCitation[];
  addCitation: (citation: Citation, visaCategory?: QueryType | null) => void;
  removeCitation: (id: string) => void;
  updateNotes: (id: string, notes: string) => void;
  addTag: (id: string, tag: string) => void;
  removeTag: (id: string, tag: string) => void;
  isSaved: (citationString: string) => boolean;
}

export const useCitationsStore = create<CitationsState>()(
  devtools(
    persist(
      (set, get) => ({
        saved: [],
        addCitation: (citation, visaCategory = null) =>
          set(
            (state) => {
              if (state.saved.some((c) => c.citation_string === citation.citation_string)) {
                return state;
              }
              const newCitation: SavedCitation = {
                ...citation,
                id: `c_${Date.now()}`,
                saved_at: new Date().toISOString(),
                notes: "",
                tags: [],
                visa_category: visaCategory,
              };
              return { saved: [newCitation, ...state.saved] };
            },
            false,
            "citations/addCitation"
          ),
        removeCitation: (id) =>
          set(
            (state) => ({ saved: state.saved.filter((c) => c.id !== id) }),
            false,
            "citations/removeCitation"
          ),
        updateNotes: (id, notes) =>
          set(
            (state) => ({
              saved: state.saved.map((c) => (c.id === id ? { ...c, notes } : c)),
            }),
            false,
            "citations/updateNotes"
          ),
        addTag: (id, tag) =>
          set(
            (state) => ({
              saved: state.saved.map((c) =>
                c.id === id && !c.tags.includes(tag) ? { ...c, tags: [...c.tags, tag] } : c
              ),
            }),
            false,
            "citations/addTag"
          ),
        removeTag: (id, tag) =>
          set(
            (state) => ({
              saved: state.saved.map((c) =>
                c.id === id ? { ...c, tags: c.tags.filter((t) => t !== tag) } : c
              ),
            }),
            false,
            "citations/removeTag"
          ),
        isSaved: (citationString) => get().saved.some((c) => c.citation_string === citationString),
      }),
      { name: "vakeel-citations" }
    ),
    { name: "vakeel/citations" }
  )
);

// ---------------------------------------------------------------------------
// UI store — layout chrome, command palette, panel visibility
// ---------------------------------------------------------------------------

interface UIState {
  sidebarCollapsed: boolean;
  commandPaletteOpen: boolean;
  graphPanelOpen: boolean;
  historyPanelOpen: boolean;
  activeGraphNodeId: string | null;
  toggleSidebar: () => void;
  setCommandPaletteOpen: (open: boolean) => void;
  setGraphPanelOpen: (open: boolean) => void;
  toggleHistoryPanel: () => void;
  setHistoryPanelOpen: (open: boolean) => void;
  setActiveGraphNodeId: (nodeId: string | null) => void;
}

export const useUIStore = create<UIState>()(
  devtools(
    (set) => ({
      sidebarCollapsed: false,
      commandPaletteOpen: false,
      graphPanelOpen: false,
      historyPanelOpen: false,
      activeGraphNodeId: null,
      toggleSidebar: () =>
        set(
          (state) => ({ sidebarCollapsed: !state.sidebarCollapsed }),
          false,
          "ui/toggleSidebar"
        ),
      setCommandPaletteOpen: (commandPaletteOpen) =>
        set({ commandPaletteOpen }, false, "ui/setCommandPaletteOpen"),
      setGraphPanelOpen: (graphPanelOpen) =>
        set({ graphPanelOpen }, false, "ui/setGraphPanelOpen"),
      toggleHistoryPanel: () =>
        set(
          (state) => ({ historyPanelOpen: !state.historyPanelOpen }),
          false,
          "ui/toggleHistoryPanel"
        ),
      setHistoryPanelOpen: (historyPanelOpen) =>
        set({ historyPanelOpen }, false, "ui/setHistoryPanelOpen"),
      setActiveGraphNodeId: (activeGraphNodeId) =>
        set({ activeGraphNodeId }, false, "ui/setActiveGraphNodeId"),
    }),
    { name: "vakeel/ui" }
  )
);

// ---------------------------------------------------------------------------
// Auth store — current user/firm session, persisted to localStorage
// ---------------------------------------------------------------------------

interface AuthState {
  user: User | null;
  firm: Firm | null;
  isAuthenticated: boolean;
  setSession: (user: User, firm: Firm) => void;
  clearSession: () => void;
}

export const useAuthStore = create<AuthState>()(
  devtools(
    persist(
      (set) => ({
        user: null,
        firm: null,
        isAuthenticated: false,
        setSession: (user, firm) =>
          set({ user, firm, isAuthenticated: true }, false, "auth/setSession"),
        clearSession: () =>
          set(
            { user: null, firm: null, isAuthenticated: false },
            false,
            "auth/clearSession"
          ),
      }),
      { name: "vakeel-auth" }
    ),
    { name: "vakeel/auth" }
  )
);

// ---------------------------------------------------------------------------
// Profile store — avatar & display preferences, persisted to localStorage
// ---------------------------------------------------------------------------

interface ProfileState {
  avatarDataUrl: string | null;
  timezone: string;
  setAvatar: (dataUrl: string | null) => void;
  setTimezone: (timezone: string) => void;
  ensureTimezone: () => void;
}

// timezone defaults to "" (deterministic across server and client) and is only
// resolved to the browser's actual zone after mount — reading it at module
// init would run during SSR too, where the server's zone can differ from the
// visitor's and trigger a hydration mismatch.
export const useProfileStore = create<ProfileState>()(
  devtools(
    persist(
      (set, get) => ({
        avatarDataUrl: null,
        timezone: "",
        setAvatar: (avatarDataUrl) => set({ avatarDataUrl }, false, "profile/setAvatar"),
        setTimezone: (timezone) => set({ timezone }, false, "profile/setTimezone"),
        ensureTimezone: () => {
          if (!get().timezone) {
            set(
              { timezone: Intl.DateTimeFormat().resolvedOptions().timeZone },
              false,
              "profile/ensureTimezone"
            );
          }
        },
      }),
      { name: "vakeel-profile" }
    ),
    { name: "vakeel/profile" }
  )
);

// ---------------------------------------------------------------------------
// Firm store — team members & pending invites, persisted to localStorage
// ---------------------------------------------------------------------------

interface FirmState {
  members: TeamMember[];
  pendingInvites: PendingInvite[];
  seedSelf: (member: TeamMember) => void;
  inviteMember: (email: string, role: UserRole) => void;
  cancelInvite: (email: string) => void;
  removeMember: (id: string) => void;
  changeMemberRole: (id: string, role: UserRole) => void;
}

export const useFirmStore = create<FirmState>()(
  devtools(
    persist(
      (set, get) => ({
        members: [],
        pendingInvites: [],
        seedSelf: (member) =>
          set(
            (state) =>
              state.members.some((m) => m.id === member.id)
                ? state
                : { members: [member, ...state.members] },
            false,
            "firm/seedSelf"
          ),
        inviteMember: (email, role) => {
          if (get().pendingInvites.some((invite) => invite.email === email)) return;
          set(
            (state) => ({
              pendingInvites: [
                { email, role, sent_at: new Date().toISOString() },
                ...state.pendingInvites,
              ],
            }),
            false,
            "firm/inviteMember"
          );
        },
        cancelInvite: (email) =>
          set(
            (state) => ({
              pendingInvites: state.pendingInvites.filter((invite) => invite.email !== email),
            }),
            false,
            "firm/cancelInvite"
          ),
        removeMember: (id) =>
          set(
            (state) => ({ members: state.members.filter((m) => m.id !== id) }),
            false,
            "firm/removeMember"
          ),
        changeMemberRole: (id, role) =>
          set(
            (state) => ({
              members: state.members.map((m) => (m.id === id ? { ...m, role } : m)),
            }),
            false,
            "firm/changeMemberRole"
          ),
      }),
      { name: "vakeel-firm" }
    ),
    { name: "vakeel/firm" }
  )
);

// ---------------------------------------------------------------------------
// Preferences store — research defaults, persisted to localStorage
// ---------------------------------------------------------------------------

interface PreferencesState {
  defaultVisaCategory: QueryType;
  defaultCircuitScope: string;
  streamingMode: boolean;
  weeklyDigest: boolean;
  setDefaultVisaCategory: (value: QueryType) => void;
  setDefaultCircuitScope: (value: string) => void;
  setStreamingMode: (value: boolean) => void;
  setWeeklyDigest: (value: boolean) => void;
}

export const usePreferencesStore = create<PreferencesState>()(
  devtools(
    persist(
      (set) => ({
        defaultVisaCategory: "All",
        defaultCircuitScope: "All Circuits",
        streamingMode: true,
        weeklyDigest: true,
        setDefaultVisaCategory: (defaultVisaCategory) =>
          set({ defaultVisaCategory }, false, "preferences/setDefaultVisaCategory"),
        setDefaultCircuitScope: (defaultCircuitScope) =>
          set({ defaultCircuitScope }, false, "preferences/setDefaultCircuitScope"),
        setStreamingMode: (streamingMode) =>
          set({ streamingMode }, false, "preferences/setStreamingMode"),
        setWeeklyDigest: (weeklyDigest) =>
          set({ weeklyDigest }, false, "preferences/setWeeklyDigest"),
      }),
      { name: "vakeel-preferences" }
    ),
    { name: "vakeel/preferences" }
  )
);

// ---------------------------------------------------------------------------
// API key store — demo client-generated key, persisted to localStorage
// ---------------------------------------------------------------------------

function generateApiKey() {
  const random = crypto.randomUUID().replace(/-/g, "");
  return `vak_live_${random}`;
}

interface ApiKeyState {
  apiKey: string;
  regenerate: () => void;
  ensureApiKey: () => void;
}

// apiKey defaults to "" (deterministic across server and client renders) and is
// only generated client-side after mount — crypto.randomUUID() at module init
// would produce a different value during SSR vs. client hydration and trigger
// a hydration mismatch.
export const useApiKeyStore = create<ApiKeyState>()(
  devtools(
    persist(
      (set, get) => ({
        apiKey: "",
        regenerate: () => set({ apiKey: generateApiKey() }, false, "apiKey/regenerate"),
        ensureApiKey: () => {
          if (!get().apiKey) set({ apiKey: generateApiKey() }, false, "apiKey/ensureApiKey");
        },
      }),
      { name: "vakeel-api-key" }
    ),
    { name: "vakeel/apiKey" }
  )
);
