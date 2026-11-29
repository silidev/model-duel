export type DuelMode = "live_copy" | "dispatch" | "post_hoc";

export interface ModelOption {
  id: string;
  label: string;
}

export interface ConversationSummary {
  id: string;
  primary_model: string;
  models_used: string[];
  updated_at: string;
  prompt_preview: string;
}

export interface SlotStats {
  input_tokens: number;
  cache_read_tokens: number;
  output_tokens: number;
  total_tokens: number;
  duration_seconds: number;
  planner_turns: number;
  tool_calls: number;
  tool_errors: number;
}

export interface RevealSlot {
  conversation_id: string;
  conversation_link: string;
  primary_model: string;
  models_used: string[];
  directory: string | null;
  target_path: string | null;
  stats: SlotStats;
}

export interface RevealData {
  judge_model: string;
  A: RevealSlot;
  B: RevealSlot;
  copy_isolation_violations?: string[];
}

export interface DuelJob {
  job_id: string;
  mode: DuelMode;
  status: "running" | "judging" | "done" | "error";
  stage_detail: string;
  created_at: string;
  models: string[];
  judge_model: string;
  target_path?: string | null;
  blind_packet?: string | null;
  blind_verdict?: string | null;
  judge_conversation_id?: string | null;
  report?: string | null;
  reveal_data?: RevealData | null;
  copy_isolation_violations?: string[];
  error?: string | null;
}

export interface BootstrapData {
  models: ModelOption[];
  defaultJudgeModel: string;
  lsConnected: boolean;
  recentConversations: ConversationSummary[];
  jobs: DuelJob[];
  initial?: { mode?: DuelMode; targetPath?: string; prompt?: string };
}

export interface BrowseEntry {
  name: string;
  path: string;
  kind: "dir" | "file";
}

export interface BrowseResult {
  current: string;
  parent: string | null;
  entries: BrowseEntry[];
}
