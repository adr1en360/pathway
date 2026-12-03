"use client";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import {
  DEMO_FACTS,
  handleBlocker as engineBlocker,
  loadRoute,
  type DocItem,
  type Facts,
  type ProgrammeResult,
  type RouteNotice,
  type RouteStep,
} from "./engine";

export type StepState = "not-started" | "doing" | "waiting" | "blocked" | "done";
export type Journey = Record<string, StepState>;
export type Blockers = Record<string, { report: string; fix: string }>;

type EngineState = { loading: boolean; error: string | null };

type Store = {
  facts: Facts | null;
  setFacts: (f: Facts) => void;
  journey: Journey;
  setStep: (id: string, s: StepState) => void;
  blockers: Blockers;
  setBlocker: (id: string, report: string, fix: string) => void;
  loadDemo: (withJourney: boolean) => void;
  reset: () => void;
  ready: boolean;
  // from the engine
  steps: RouteStep[];
  docs: DocItem[];
  verdicts: ProgrammeResult[];
  notices: RouteNotice[];
  engine: EngineState;
  askBlocker: (programmeId: string, report: string) => Promise<{ matched: boolean; question: string }>;
  confirmBlocker: (programmeId: string, report: string) => Promise<string>;
};

const Ctx = createContext<Store | null>(null);
const KEY = "pathway-state-v1";

export function StoreProvider({ children }: { children: ReactNode }) {
  const [facts, setFactsState] = useState<Facts | null>(null);
  const [journey, setJourney] = useState<Journey>({});
  const [blockers, setBlockers] = useState<Blockers>({});
  const [ready, setReady] = useState(false);

  const [steps, setSteps] = useState<RouteStep[]>([]);
  const [docs, setDocs] = useState<DocItem[]>([]);
  const [verdicts, setVerdicts] = useState<ProgrammeResult[]>([]);
  const [notices, setNotices] = useState<RouteNotice[]>([]);
  const [engineSteps, setEngineSteps] = useState<string[]>([]);
  const [engine, setEngine] = useState<EngineState>({ loading: false, error: null });

  useEffect(() => {
    try {
      const raw = localStorage.getItem(KEY);
      if (raw) {
        const s = JSON.parse(raw);
        setFactsState(s.facts ?? null);
        setJourney(s.journey ?? {});
        setBlockers(s.blockers ?? {});
      }
    } catch {
      /* fresh start */
    }
    setReady(true);
  }, []);

  useEffect(() => {
    if (ready) localStorage.setItem(KEY, JSON.stringify({ facts, journey, blockers }));
  }, [facts, journey, blockers, ready]);

  // The engine answers; this effect only carries the answer into state.
  useEffect(() => {
    if (!facts) {
      setSteps([]);
      setDocs([]);
      setVerdicts([]);
      setNotices([]);
      setEngineSteps([]);
      return;
    }
    let live = true;
    setEngine({ loading: true, error: null });
    loadRoute(facts)
      .then((r) => {
        if (!live) return;
        setSteps(r.steps);
        setDocs(r.docs);
        setVerdicts(r.verdicts);
        setNotices(r.notices);
        setEngineSteps(r.engineSteps);
        setEngine({ loading: false, error: null });
      })
      .catch((e: unknown) => {
        if (!live) return;
        setEngine({ loading: false, error: e instanceof Error ? e.message : String(e) });
      });
    return () => {
      live = false;
    };
  }, [facts]);

  const candidates = engineSteps.filter((s) => s.startsWith("doc-") || s.startsWith("apply-"));

  const store: Store = {
    facts,
    journey,
    blockers,
    ready,
    steps,
    docs,
    verdicts,
    notices,
    engine,
    setFacts: (f) => setFactsState(f),
    setStep: (id, s) => setJourney((j) => ({ ...j, [id]: s })),
    setBlocker: (id, report, fix) => setBlockers((b) => ({ ...b, [id]: { report, fix } })),
    loadDemo: (withJourney) => {
      setFactsState(DEMO_FACTS);
      if (withJourney) {
        setJourney({ snap: "done", school: "done", medicaid: "blocked", wic: "doing", ccdf: "waiting" });
        setBlockers({
          medicaid: {
            report: "The office would not take my proof of address.",
            fix: "The rules in Indiana accept a written statement from a third party who confirms where you live. Ask a neighbour or your landlord to write it, then send it in again.",
          },
        });
      } else {
        setJourney({});
        setBlockers({});
      }
    },
    reset: () => {
      setFactsState(null);
      setJourney({});
      setBlockers({});
      localStorage.removeItem(KEY);
    },
    askBlocker: async (programmeId, report) => {
      const r = await engineBlocker(programmeId, report, false, candidates);
      return { matched: r.matched, question: r.question ?? r.text };
    },
    confirmBlocker: async (programmeId, report) => {
      const r = await engineBlocker(programmeId, report, true, candidates);
      return r.text;
    },
  };

  return <Ctx.Provider value={store}>{children}</Ctx.Provider>;
}

export function usePathway(): Store {
  const s = useContext(Ctx);
  if (!s) throw new Error("store missing");
  return s;
}