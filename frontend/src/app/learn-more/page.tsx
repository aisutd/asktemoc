import type { Metadata } from "next";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

export const metadata: Metadata = {
  title: "Learn More - Ask Temoc",
  description:
    "How Ask Temoc answers UT Dallas students' questions from UTD's own web pages, and what it can't do yet.",
};

const steps = [
  {
    title: "You ask a question",
    body: "Ask about degree requirements, registration, tuition and financial aid, housing, health services and other parts of student life at UTD.",
  },
  {
    title: "Temoc searches UTD's pages",
    body: "Ask Temoc finds the most relevant passages from the UTD undergraduate and graduate catalogs and from student-facing utdallas.edu sites.",
  },
  {
    title: "You get an answer with sources",
    body: "The answer streams in with links to the pages it was based on, so you can check them yourself.",
  },
];

const notes = [
  "You sign in with your UT Dallas (@utdallas.edu) account to chat. Your conversations are saved to your account.",
  "Each question is answered on its own. Temoc doesn't use your earlier messages when it answers, so include the details it needs in every question.",
  "Some topics aren't covered: parking and transit, dining, news and events, and the class schedule in Coursebook.",
  "Temoc's copies of UTD's pages can be out of date, and its answers can be wrong. Check the linked source, and confirm important decisions with the office in charge or your academic advisor.",
];

export default function LearnMore() {
  return (
    <main className="px-4 sm:px-8 md:px-16 lg:px-24 xl:px-40 py-8 sm:py-12 md:py-16">
      <div className="max-w-4xl">
        <h1 className="text-3xl sm:text-4xl md:text-5xl font-bold text-black mb-4 sm:mb-6">
          What is <span className="text-utd-primary">Ask Temoc</span>?
        </h1>
        <p className="text-base sm:text-lg text-muted-foreground mb-10 sm:mb-12">
          Ask Temoc is a chatbot that answers UT Dallas students&apos; questions
          using UTD&apos;s own web pages. It&apos;s built by the UTD AI Society.
        </p>

        <h2 className="text-2xl sm:text-3xl font-bold text-utd-secondary mb-6">
          How it works
        </h2>
        <ol className="grid gap-4 sm:gap-6 md:grid-cols-3 mb-10 sm:mb-12">
          {steps.map((step, i) => (
            <li key={step.title}>
              <Card className="h-full">
                <CardHeader>
                  <span className="text-sm font-semibold text-utd-primary">
                    Step {i + 1}
                  </span>
                  <CardTitle>{step.title}</CardTitle>
                </CardHeader>
                <CardContent className="text-sm text-muted-foreground">
                  {step.body}
                </CardContent>
              </Card>
            </li>
          ))}
        </ol>

        <h2 className="text-2xl sm:text-3xl font-bold text-utd-secondary mb-6">
          Good to know
        </h2>
        <ul className="list-disc pl-6 space-y-3 text-base text-muted-foreground mb-10 sm:mb-12">
          {notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>

        <h2 className="text-2xl sm:text-3xl font-bold text-utd-secondary mb-4">
          Try it
        </h2>
        <p className="text-base text-muted-foreground mb-6">
          For example, ask: &ldquo;What are the core requirements for the BS in
          Computer Science?&rdquo;
        </p>
        <Button
          className="bg-utd-secondary hover:bg-utd-primary/80 px-8 py-6 text-base"
          asChild
        >
          <Link href="/chat">Get Started</Link>
        </Button>
      </div>
    </main>
  );
}
