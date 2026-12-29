export type Owner = {
  owner_id: string;
  display_name: string;
  pets: string[];
};

export type Pet = {
  pet_id: string;
  name: string;
  species: string;
  breed: string | null;
  policy_ids: string[];
};

export type Invoice = {
  invoice_id: string;
  pet_id: string | null;
  pet_name: string | null;
  clinic_name: string;
  date_of_service: string;
  invoice_total: string;
  invoice_number: string;
};

export type DocumentRecord = {
  document_id: string;
  document_type: string;
  original_filename: string;
  pet_id: string | null;
  page_count: number | null;
};

export type Investigation = {
  investigation_id: string;
  invoice_id: string;
  steps: { step: string; status: string; detail: string; tool_name: string | null }[];
  claim_package: {
    package_id: string;
    owner_review_status: string;
    missing_documents: { document_type: string; reason: string }[];
    supporting_citations: { section: string | null; quote: string; source_path: string | null }[];
    reimbursement: {
      estimated_reimbursement: string | null;
      status: string;
      invoice_total: string;
      deductible_applied: string;
      reimbursement_percentage: string | null;
    };
  } | null;
  reimbursement: {
    estimated_reimbursement: string | null;
    status: string;
  } | null;
  missing_documents: { document_type: string; reason: string }[];
  approval_request: { status: string; submitted_to_insurer: boolean; message: string } | null;
};

export type PackageSummary = {
  package_id: string;
  invoice_id: string;
  pet_id: string;
  owner_review_status: string;
  reimbursement: { estimated_reimbursement: string | null; status: string };
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    credentials: "include",
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const payload = await response.json();
      detail = payload.detail ?? detail;
    } catch {
      detail = await response.text();
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return response.json() as Promise<T>;
}

export const api = {
  owners: () => request<Owner[]>("/api/owners"),
  session: () => request<Owner>("/api/session"),
  signIn: (owner_id: string) =>
    request<Owner>("/api/session", { method: "POST", body: JSON.stringify({ owner_id }) }),
  signOut: () => request<{ signed_out: boolean }>("/api/session", { method: "DELETE" }),
  pets: () => request<Pet[]>("/api/pets"),
  pet: (petId: string) => request<{ pet: Pet; policy: Record<string, unknown>; claim_history: unknown[] }>(`/api/pets/${petId}`),
  invoices: () => request<Invoice[]>("/api/invoices"),
  documents: () => request<DocumentRecord[]>("/api/documents"),
  upload: (file: File, documentType: string, petId: string) => {
    const body = new FormData();
    body.append("file", file);
    body.append("document_type", documentType);
    body.append("pet_id", petId);
    return request<DocumentRecord>("/api/documents", { method: "POST", body });
  },
  extract: (documentId: string) =>
    request<Record<string, unknown>>(`/api/documents/${documentId}/extract`, { method: "POST" }),
  investigate: (invoiceId: string) =>
    request<Investigation>("/api/investigations", {
      method: "POST",
      body: JSON.stringify({ invoice_id: invoiceId, mode: "offline" }),
    }),
  packages: () => request<PackageSummary[]>("/api/packages"),
  packageDetail: (packageId: string) =>
    request<{ package: Record<string, unknown>; approval: Record<string, unknown> }>(
      `/api/packages/${packageId}`,
    ),
  approve: (packageId: string, note: string) =>
    request<Record<string, unknown>>(`/api/packages/${packageId}/approve`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),
  reject: (packageId: string, note: string) =>
    request<Record<string, unknown>>(`/api/packages/${packageId}/reject`, {
      method: "POST",
      body: JSON.stringify({ note }),
    }),
  ask: (policyId: string, question: string) =>
    request<{
      interpretation: string;
      disclaimer: string;
      policy_evidence: { section: string | null; quote: string }[];
    }>("/api/rag/ask", {
      method: "POST",
      body: JSON.stringify({ policy_id: policyId, question }),
    }),
};
