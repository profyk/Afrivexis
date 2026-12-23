"use client";
import Link from "@afrivexis/ui/link";
import { Act, useApp } from "@afrivexis/ui/client";
export function LessonDone({ id, done }: { id: string; done?: boolean }) {
  const { api, signedIn } = useApp();
  if (signedIn === null) return null;
  return <div className="mt-8 rounded-[10px] bg-sky p-5">{signedIn ? <Act className="btn btn-main" done="Well done. Your progress is saved." run={() => api(`/content/lessons/${id}/done`, { method: "PUT" })}>{done ? "Mark as finished again" : "I finished this lesson"}</Act> : <p><Link className="link" href="/sign-up">Join free</Link> to keep track of the lessons you finish.</p>}</div>;
}
