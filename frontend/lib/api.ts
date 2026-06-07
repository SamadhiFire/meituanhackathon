import type {
  ConversationState,
  ConfirmWithPaymentResponse,
  CreateConversationRequest,
  CreatePaymentSplitRequest,
  GroupTurnRequest,
  GroupTurnResponse,
  HealthResponse,
  InviteMemberRequest,
  PaymentSplitResponse,
  TurnRequest,
  TurnResponse,
} from "./types";


const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8010";


async function readJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = "";
    try {
      const payload = await response.json();
      detail =
        typeof payload.detail === "string"
          ? payload.detail
          : payload.detail?.code ?? "";
    } catch {
      detail = "";
    }
    const messageMap: Record<string, string> = {
      split_bill_requires_at_least_two_payers: "AA 至少需要两位成员参与。",
      stale_plan_version: "当前方案版本已更新，请先查看最新方案再确认。",
      stale_plan_id: "当前选择的方案已更新，请重新选择一版。",
      only_owner_can_confirm_with_payment: "仅发起人可以设置付款并确认执行。",
      only_owner_can_create_payment: "仅发起人可以设置付款方式。",
    };
    throw new Error(messageMap[detail] ?? `请求失败：${response.status}`);
  }

  return (await response.json()) as T;
}


export async function getHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/api/health`, {
    credentials: "include",
    cache: "no-store",
  });

  return readJson<HealthResponse>(response);
}


export async function postTurn(payload: TurnRequest): Promise<TurnResponse> {
  const response = await fetch(`${API_BASE_URL}/api/turn`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    credentials: "include",
    cache: "no-store",
    body: JSON.stringify(payload),
  });

  return readJson<TurnResponse>(response);
}


export async function listConversations(): Promise<ConversationState[]> {
  const response = await fetch(`${API_BASE_URL}/api/conversations`, {
    credentials: "include",
    cache: "no-store",
  });

  return readJson<ConversationState[]>(response);
}


export async function createConversation(
  payload: CreateConversationRequest,
): Promise<ConversationState> {
  const response = await fetch(`${API_BASE_URL}/api/conversations`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    credentials: "include",
    cache: "no-store",
    body: JSON.stringify(payload),
  });

  return readJson<ConversationState>(response);
}


export async function getConversation(conversationId: string): Promise<ConversationState> {
  const response = await fetch(`${API_BASE_URL}/api/conversations/${conversationId}`, {
    credentials: "include",
    cache: "no-store",
  });

  return readJson<ConversationState>(response);
}


export async function inviteMember(
  conversationId: string,
  payload: InviteMemberRequest,
): Promise<ConversationState> {
  const response = await fetch(`${API_BASE_URL}/api/conversations/${conversationId}/invite`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    credentials: "include",
    cache: "no-store",
    body: JSON.stringify(payload),
  });

  return readJson<ConversationState>(response);
}


export async function postGroupTurn(
  conversationId: string,
  payload: GroupTurnRequest,
): Promise<GroupTurnResponse> {
  const response = await fetch(`${API_BASE_URL}/api/conversations/${conversationId}/turn`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    credentials: "include",
    cache: "no-store",
    body: JSON.stringify(payload),
  });

  return readJson<GroupTurnResponse>(response);
}


export async function createPaymentSplit(
  conversationId: string,
  payload: CreatePaymentSplitRequest,
): Promise<PaymentSplitResponse> {
  const response = await fetch(`${API_BASE_URL}/api/conversations/${conversationId}/payment`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    credentials: "include",
    cache: "no-store",
    body: JSON.stringify(payload),
  });

  return readJson<PaymentSplitResponse>(response);
}


export async function confirmWithPayment(
  conversationId: string,
  payload: CreatePaymentSplitRequest,
): Promise<ConfirmWithPaymentResponse> {
  const response = await fetch(`${API_BASE_URL}/api/conversations/${conversationId}/confirm-with-payment`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    credentials: "include",
    cache: "no-store",
    body: JSON.stringify(payload),
  });

  return readJson<ConfirmWithPaymentResponse>(response);
}
