import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  api,
  type DocumentRecord,
  type Investigation,
  type Invoice,
  type Owner,
  type PackageSummary,
  type Pet,
} from "./api";

type View = "overview" | "pets" | "documents" | "investigate" | "packages" | "policy";

const NAV: { id: View; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "pets", label: "Pets" },
  { id: "documents", label: "Documents" },
  { id: "investigate", label: "Investigate" },
  { id: "packages", label: "Packages" },
  { id: "policy", label: "Policy" },
];

export default function App() {
  const [owner, setOwner] = useState<Owner | null>(null);
  const [owners, setOwners] = useState<Owner[]>([]);
  const [view, setView] = useState<View>("overview");
  const [error, setError] = useState<string | null>(null);
  const [pets, setPets] = useState<Pet[]>([]);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [packages, setPackages] = useState<PackageSummary[]>([]);
  const [investigation, setInvestigation] = useState<Investigation | null>(null);

  useEffect(() => {
    api.owners().then(setOwners).catch((err: Error) => setError(err.message));
    api
      .session()
      .then(setOwner)
      .catch(() => setOwner(null));
  }, []);

  useEffect(() => {
    if (!owner) {
      return;
    }
    Promise.all([api.pets(), api.invoices(), api.documents(), api.packages()])
      .then(([nextPets, nextInvoices, nextDocuments, nextPackages]) => {
        setPets(nextPets);
        setInvoices(nextInvoices);
        setDocuments(nextDocuments);
        setPackages(nextPackages);
      })
      .catch((err: Error) => setError(err.message));
  }, [owner]);

  async function refreshWorkspace() {
    const [nextPets, nextInvoices, nextDocuments, nextPackages] = await Promise.all([
      api.pets(),
      api.invoices(),
      api.documents(),
      api.packages(),
    ]);
    setPets(nextPets);
    setInvoices(nextInvoices);
    setDocuments(nextDocuments);
    setPackages(nextPackages);
  }

  if (!owner) {
    return (
      <main className="mx-auto flex min-h-screen max-w-4xl flex-col justify-center px-6 py-12">
        <p className="text-sm uppercase tracking-[0.2em] text-teal-800">ClaimPaw</p>
        <h1 className="mt-3 text-4xl font-semibold text-stone-900">Prepare a claim. You stay in control.</h1>
        <p className="mt-4 max-w-2xl text-stone-700">
          Sign in as a synthetic demo owner. The dashboard uses a local session cookie. Amazon Cognito is
          reserved for a later AWS phase. ClaimPaw never submits a claim to an insurer.
        </p>
        {error ? <p className="mt-4 text-red-700">{error}</p> : null}
        <div className="mt-8 grid gap-4 md:grid-cols-2">
          {owners.map((item) => (
            <button
              key={item.owner_id}
              className="rounded-2xl border border-stone-300 bg-white p-6 text-left shadow-sm hover:border-teal-700"
              onClick={async () => {
                setError(null);
                try {
                  setOwner(await api.signIn(item.owner_id));
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Sign-in failed");
                }
              }}
            >
              <div className="text-lg font-semibold">{item.display_name}</div>
              <div className="mt-1 text-sm text-stone-600">{item.owner_id}</div>
              <div className="mt-3 text-sm text-teal-800">Pets: {item.pets.join(", ")}</div>
            </button>
          ))}
        </div>
      </main>
    );
  }

  return (
    <div className="min-h-screen">
      <header className="border-b border-stone-300 bg-[#1f4d43] text-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div>
            <div className="text-xs uppercase tracking-[0.2em] text-teal-100">ClaimPaw</div>
            <div className="text-xl font-semibold">Claims preparation dashboard</div>
          </div>
          <div className="text-right text-sm">
            <div>{owner.display_name}</div>
            <button
              className="mt-1 text-teal-100 underline"
              onClick={async () => {
                await api.signOut();
                setOwner(null);
                setInvestigation(null);
                setView("overview");
                setError(null);
                setPets([]);
                setInvoices([]);
                setDocuments([]);
                setPackages([]);
              }}
            >
              Sign out
            </button>
          </div>
        </div>
      </header>
      <div className="mx-auto grid max-w-6xl gap-6 px-6 py-6 md:grid-cols-[180px_1fr]">
        <nav className="flex flex-col gap-2">
          {NAV.map((item) => (
            <button
              key={item.id}
              className={`rounded-xl px-3 py-2 text-left ${
                view === item.id ? "bg-teal-800 text-white" : "bg-white text-stone-800"
              }`}
              onClick={() => setView(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>
        <section className="rounded-3xl bg-white p-6 shadow-sm">
          {error ? <p className="mb-4 text-red-700">{error}</p> : null}
          {view === "overview" ? (
            <Overview pets={pets} invoices={invoices} packages={packages} investigation={investigation} />
          ) : null}
          {view === "pets" ? <PetsView pets={pets} /> : null}
          {view === "documents" ? (
            <DocumentsView
              pets={pets}
              documents={documents}
              onChanged={refreshWorkspace}
              onError={setError}
            />
          ) : null}
          {view === "investigate" ? (
            <InvestigateView
              invoices={invoices}
              investigation={investigation}
              onInvestigated={async (result) => {
                setInvestigation(result);
                await refreshWorkspace();
                setView("investigate");
              }}
              onError={setError}
            />
          ) : null}
          {view === "packages" ? (
            <PackagesView packages={packages} onChanged={refreshWorkspace} onError={setError} />
          ) : null}
          {view === "policy" ? <PolicyView pets={pets} onError={setError} /> : null}
        </section>
      </div>
      <footer className="mx-auto max-w-6xl px-6 pb-8 text-sm text-stone-600">
        Estimates are preparation aids based on synthetic policy terms. They are not coverage
        determinations and do not guarantee insurer approval.
      </footer>
    </div>
  );
}

function Overview({
  pets,
  invoices,
  packages,
  investigation,
}: {
  pets: Pet[];
  invoices: Invoice[];
  packages: PackageSummary[];
  investigation: Investigation | null;
}) {
  return (
    <div>
      <h2 className="text-2xl font-semibold">Overview</h2>
      <div className="mt-4 grid gap-4 md:grid-cols-3">
        <Stat label="Pets" value={String(pets.length)} />
        <Stat label="Invoices" value={String(invoices.length)} />
        <Stat label="Packages" value={String(packages.length)} />
      </div>
      {investigation?.claim_package ? (
        <div className="mt-6 rounded-2xl bg-teal-50 p-4">
          <div className="font-medium">Latest investigation</div>
          <p className="mt-2 text-sm">
            Package {investigation.claim_package.package_id} · estimated reimbursement{" "}
            {investigation.reimbursement?.estimated_reimbursement ?? "indeterminate"}
          </p>
        </div>
      ) : (
        <p className="mt-6 text-stone-600">Run an investigation to see progress, evidence, and a review package.</p>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl bg-stone-100 p-4">
      <div className="text-sm text-stone-600">{label}</div>
      <div className="mt-1 text-3xl font-semibold">{value}</div>
    </div>
  );
}

function PetsView({ pets }: { pets: Pet[] }) {
  const [selected, setSelected] = useState<string | null>(pets[0]?.pet_id ?? null);
  const [detail, setDetail] = useState<string>("");

  useEffect(() => {
    if (!selected) {
      return;
    }
    api
      .pet(selected)
      .then((payload) => setDetail(JSON.stringify(payload, null, 2)))
      .catch((err: Error) => setDetail(err.message));
  }, [selected]);

  return (
    <div>
      <h2 className="text-2xl font-semibold">Pets and policies</h2>
      <div className="mt-4 flex flex-wrap gap-2">
        {pets.map((pet) => (
          <button
            key={pet.pet_id}
            className={`rounded-full px-4 py-2 ${selected === pet.pet_id ? "bg-teal-800 text-white" : "bg-stone-100"}`}
            onClick={() => setSelected(pet.pet_id)}
          >
            {pet.name}
          </button>
        ))}
      </div>
      <pre className="mt-4 overflow-auto rounded-2xl bg-stone-950 p-4 text-xs text-stone-100">{detail}</pre>
    </div>
  );
}

function DocumentsView({
  pets,
  documents,
  onChanged,
  onError,
}: {
  pets: Pet[];
  documents: DocumentRecord[];
  onChanged: () => Promise<void>;
  onError: (message: string | null) => void;
}) {
  const [petId, setPetId] = useState(pets[0]?.pet_id ?? "");
  const [documentType, setDocumentType] = useState("veterinary_invoice");
  const [extraction, setExtraction] = useState<string>("");

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fileInput = form.elements.namedItem("file") as HTMLInputElement;
    const file = fileInput.files?.[0];
    if (!file) {
      onError("Choose a PDF to upload.");
      return;
    }
    onError(null);
    try {
      await api.upload(file, documentType, petId);
      await onChanged();
      form.reset();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Upload failed");
    }
  }

  return (
    <div>
      <h2 className="text-2xl font-semibold">Documents</h2>
      <form className="mt-4 grid gap-3 md:grid-cols-4" onSubmit={onSubmit}>
        <select className="rounded-xl border border-stone-300 px-3 py-2" value={petId} onChange={(e) => setPetId(e.target.value)}>
          {pets.map((pet) => (
            <option key={pet.pet_id} value={pet.pet_id}>
              {pet.name}
            </option>
          ))}
        </select>
        <select
          className="rounded-xl border border-stone-300 px-3 py-2"
          value={documentType}
          onChange={(e) => setDocumentType(e.target.value)}
        >
          <option value="veterinary_invoice">Veterinary invoice</option>
          <option value="medical_record">Medical record</option>
          <option value="insurance_policy">Insurance policy</option>
          <option value="explanation_of_benefits">Explanation of benefits</option>
        </select>
        <input className="rounded-xl border border-stone-300 px-3 py-2" type="file" name="file" accept="application/pdf" />
        <button className="rounded-xl bg-teal-800 px-4 py-2 text-white" type="submit">
          Upload PDF
        </button>
      </form>
      <ul className="mt-6 space-y-3">
        {documents.map((document) => (
          <li key={document.document_id} className="flex items-center justify-between rounded-2xl bg-stone-100 px-4 py-3">
            <div>
              <div className="font-medium">{document.original_filename}</div>
              <div className="text-sm text-stone-600">
                {document.document_id} · {document.document_type} · {document.pet_id}
              </div>
            </div>
            <button
              className="rounded-lg bg-white px-3 py-1 text-sm"
              onClick={async () => {
                try {
                  const result = await api.extract(document.document_id);
                  setExtraction(JSON.stringify(result, null, 2));
                } catch (err) {
                  onError(err instanceof Error ? err.message : "Extraction failed");
                }
              }}
            >
              Extract
            </button>
          </li>
        ))}
      </ul>
      {extraction ? (
        <pre className="mt-4 overflow-auto rounded-2xl bg-stone-950 p-4 text-xs text-stone-100">{extraction}</pre>
      ) : null}
    </div>
  );
}

function InvestigateView({
  invoices,
  investigation,
  onInvestigated,
  onError,
}: {
  invoices: Invoice[];
  investigation: Investigation | null;
  onInvestigated: (result: Investigation) => Promise<void>;
  onError: (message: string | null) => void;
}) {
  const [invoiceId, setInvoiceId] = useState(invoices[0]?.invoice_id ?? "");
  const selected = useMemo(
    () => invoices.find((invoice) => invoice.invoice_id === invoiceId) ?? invoices[0],
    [invoiceId, invoices],
  );

  return (
    <div>
      <h2 className="text-2xl font-semibold">Investigate a claim</h2>
      <div className="mt-4 flex flex-wrap gap-3">
        <select
          className="rounded-xl border border-stone-300 px-3 py-2"
          value={selected?.invoice_id ?? ""}
          onChange={(e) => setInvoiceId(e.target.value)}
        >
          {invoices.map((invoice) => (
            <option key={invoice.invoice_id} value={invoice.invoice_id}>
              {invoice.invoice_id} · {invoice.pet_name} · ${invoice.invoice_total}
            </option>
          ))}
        </select>
        <button
          className="rounded-xl bg-teal-800 px-4 py-2 text-white"
          onClick={async () => {
            if (!selected) {
              return;
            }
            onError(null);
            try {
              await onInvestigated(await api.investigate(selected.invoice_id));
            } catch (err) {
              onError(err instanceof Error ? err.message : "Investigation failed");
            }
          }}
        >
          Run offline investigation
        </button>
      </div>
      {investigation ? (
        <div className="mt-6 space-y-4">
          <ol className="space-y-2">
            {investigation.steps.map((step) => (
              <li key={`${step.tool_name}-${step.step}`} className="rounded-xl bg-stone-100 px-4 py-2 text-sm">
                <span className="font-medium">{step.tool_name}</span> · {step.status} · {step.detail}
              </li>
            ))}
          </ol>
          <div className="rounded-2xl bg-teal-50 p-4">
            <div className="font-medium">Estimated reimbursement</div>
            <div className="mt-1 text-3xl font-semibold">
              {investigation.reimbursement?.estimated_reimbursement ?? "Indeterminate"}
            </div>
            <p className="mt-2 text-sm">
              Approval status: {investigation.approval_request?.status}. Submitted to insurer:{" "}
              {String(investigation.approval_request?.submitted_to_insurer)}.
            </p>
          </div>
          <div>
            <h3 className="font-medium">Missing documents</h3>
            <ul className="mt-2 list-disc pl-5 text-sm">
              {investigation.missing_documents.map((item) => (
                <li key={item.document_type}>
                  {item.document_type}: {item.reason}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h3 className="font-medium">Policy evidence</h3>
            <ul className="mt-2 space-y-2 text-sm">
              {(investigation.claim_package?.supporting_citations ?? []).map((citation, index) => (
                <li key={`${citation.section}-${index}`} className="rounded-xl bg-stone-100 p-3">
                  <div className="font-medium">{citation.section}</div>
                  <div>{citation.quote}</div>
                </li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function PackagesView({
  packages,
  onChanged,
  onError,
}: {
  packages: PackageSummary[];
  onChanged: () => Promise<void>;
  onError: (message: string | null) => void;
}) {
  const [note, setNote] = useState("Owner reviewed");
  const [detail, setDetail] = useState<string>("");

  return (
    <div>
      <h2 className="text-2xl font-semibold">Owner review</h2>
      <p className="mt-2 text-sm text-stone-600">
        Approving a package records your decision. ClaimPaw does not submit the claim.
      </p>
      <input
        className="mt-4 w-full rounded-xl border border-stone-300 px-3 py-2"
        value={note}
        onChange={(e) => setNote(e.target.value)}
      />
      <ul className="mt-4 space-y-3">
        {packages.map((item) => (
          <li key={item.package_id} className="rounded-2xl bg-stone-100 p-4">
            <div className="font-medium">{item.package_id}</div>
            <div className="text-sm text-stone-600">
              {item.invoice_id} · {item.owner_review_status} · estimate{" "}
              {item.reimbursement?.estimated_reimbursement ?? "n/a"}
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              <button
                className="rounded-lg bg-white px-3 py-1 text-sm"
                onClick={async () => {
                  const payload = await api.packageDetail(item.package_id);
                  setDetail(JSON.stringify(payload, null, 2));
                }}
              >
                View evidence
              </button>
              <button
                className="rounded-lg bg-teal-800 px-3 py-1 text-sm text-white"
                onClick={async () => {
                  try {
                    await api.approve(item.package_id, note);
                    await onChanged();
                  } catch (err) {
                    onError(err instanceof Error ? err.message : "Approval failed");
                  }
                }}
              >
                Approve for my records
              </button>
              <button
                className="rounded-lg bg-stone-800 px-3 py-1 text-sm text-white"
                onClick={async () => {
                  try {
                    await api.reject(item.package_id, note);
                    await onChanged();
                  } catch (err) {
                    onError(err instanceof Error ? err.message : "Rejection failed");
                  }
                }}
              >
                Reject
              </button>
            </div>
          </li>
        ))}
      </ul>
      {detail ? (
        <pre className="mt-4 overflow-auto rounded-2xl bg-stone-950 p-4 text-xs text-stone-100">{detail}</pre>
      ) : null}
    </div>
  );
}

function PolicyView({ pets, onError }: { pets: Pet[]; onError: (message: string | null) => void }) {
  const [petId, setPetId] = useState(pets[0]?.pet_id ?? "");
  const [question, setQuestion] = useState("Does my policy mention coverage for dental procedures?");
  const [answer, setAnswer] = useState<string>("");
  const policyId = pets.find((pet) => pet.pet_id === petId)?.policy_ids[0] ?? "";

  return (
    <div>
      <h2 className="text-2xl font-semibold">Ask the policy</h2>
      <div className="mt-4 grid gap-3">
        <select className="rounded-xl border border-stone-300 px-3 py-2" value={petId} onChange={(e) => setPetId(e.target.value)}>
          {pets.map((pet) => (
            <option key={pet.pet_id} value={pet.pet_id}>
              {pet.name} · {pet.policy_ids[0]}
            </option>
          ))}
        </select>
        <textarea
          className="min-h-24 rounded-xl border border-stone-300 px-3 py-2"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button
          className="w-fit rounded-xl bg-teal-800 px-4 py-2 text-white"
          onClick={async () => {
            onError(null);
            try {
              const result = await api.ask(policyId, question);
              setAnswer(
                [
                  result.interpretation,
                  "",
                  ...result.policy_evidence.map((item) => `${item.section}: ${item.quote}`),
                  "",
                  result.disclaimer,
                ].join("\n"),
              );
            } catch (err) {
              onError(err instanceof Error ? err.message : "Policy question failed");
            }
          }}
        >
          Retrieve cited passages
        </button>
      </div>
      {answer ? <pre className="mt-4 whitespace-pre-wrap rounded-2xl bg-stone-100 p-4 text-sm">{answer}</pre> : null}
    </div>
  );
}
