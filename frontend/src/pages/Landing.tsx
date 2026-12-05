import { Code2, FileSearch, Globe2, Languages, ShieldCheck, Sparkles, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { Alert, Button, Field, Input } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { Logo } from "../layouts/AppLayout";
import { errorMessage } from "../services/api";

const FEATURES: { icon: LucideIcon; title: string; text: string }[] = [
  { icon: FileSearch, title: "Semantic matching", text: "Transformer embeddings compare meaning, not just shared words, at passage level." },
  { icon: Globe2, title: "Cross-lingual detection", text: "Finds the same idea expressed in English, Urdu, Arabic, Pashto, Punjabi and more." },
  { icon: Code2, title: "Structural code analysis", text: "AST and fingerprint comparison sees through renamed variables and reformatting." },
  { icon: Sparkles, title: "AI-writing indicators", text: "Transparent statistical signals, always reported with their uncertainty." },
];

const SAMPLES = [
  { lang: "English", text: "Artificial intelligence improves modern education.", dir: "ltr", font: "" },
  { lang: "اردو", text: "مصنوعی ذہانت جدید تعلیم کو بہتر بناتی ہے۔", dir: "rtl", font: "font-urdu" },
  { lang: "العربية", text: "الذكاء الاصطناعي يحسن التعليم الحديث.", dir: "rtl", font: "font-arabic" },
];

interface FormValues {
  full_name: string;
  email: string;
  password: string;
}

export function AuthForm() {
  const { login, register: registerUser } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, formState } = useForm<FormValues>({ mode: "onTouched" });
  const { errors, isSubmitting } = formState;

  const onSubmit = async (values: FormValues) => {
    setError(null);
    try {
      if (mode === "login") await login(values.email, values.password);
      else await registerUser(values.full_name, values.email, values.password);
      navigate("/dashboard");
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <div className="rounded-3xl border border-line bg-white p-6 shadow-card sm:p-8">
      <div className="mb-6 flex rounded-xl bg-ivory-100 p-1" role="tablist">
        {(["login", "register"] as const).map((m) => (
          <button
            key={m}
            role="tab"
            aria-selected={mode === m}
            onClick={() => {
              setMode(m);
              setError(null);
            }}
            className={`flex-1 rounded-lg py-2 text-sm font-medium transition-colors ${mode === m ? "bg-white text-navy-900 shadow-sm" : "text-muted"}`}
          >
            {m === "login" ? "Sign in" : "Create account"}
          </button>
        ))}
      </div>
      <form className="space-y-4" onSubmit={handleSubmit(onSubmit)} noValidate>
        {mode === "register" && (
          <Field label="Full name" htmlFor="full_name" error={errors.full_name?.message}>
            <Input
              id="full_name"
              autoComplete="name"
              {...register("full_name", { required: "Full name is required.", minLength: { value: 2, message: "Name is too short." } })}
            />
          </Field>
        )}
        <Field label="Email" htmlFor="email" error={errors.email?.message}>
          <Input
            id="email"
            type="email"
            autoComplete="email"
            {...register("email", {
              required: "Email is required.",
              pattern: { value: /^[^\s@]+@[^\s@]+\.[^\s@]+$/, message: "Enter a valid email address." },
            })}
          />
        </Field>
        <Field
          label="Password"
          htmlFor="password"
          error={errors.password?.message}
          hint={mode === "register" ? "At least 8 characters with letters and numbers." : undefined}
        >
          <Input
            id="password"
            type="password"
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            {...register("password", {
              required: "Password is required.",
              validate: (v) =>
                mode === "login" || (v.length >= 8 && /\d/.test(v) && /[a-zA-Z]/.test(v)) || "Use 8+ characters with letters and numbers.",
            })}
          />
        </Field>
        {error && <Alert>{error}</Alert>}
        <Button type="submit" className="w-full" loading={isSubmitting}>
          {mode === "login" ? "Sign in" : "Create student account"}
        </Button>
        {mode === "register" && (
          <p className="text-center text-xs text-muted">New accounts are students. An administrator can grant teacher access.</p>
        )}
      </form>
    </div>
  );
}

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-ivory-50">
      <header className="mx-auto flex max-w-7xl items-center justify-between px-6 py-5">
        <Logo />
        <span className="hidden items-center gap-2 text-sm text-muted sm:flex">
          <ShieldCheck size={16} className="text-brand-700" aria-hidden /> Academic integrity, explained
        </span>
      </header>

      <main className="mx-auto grid max-w-7xl gap-12 px-6 pb-16 pt-6 lg:grid-cols-[1.15fr_0.85fr] lg:pt-12">
        <section>
          <span className="inline-flex items-center gap-2 rounded-full border border-gold-400/50 bg-white px-3 py-1 text-xs font-medium text-navy-900">
            <Languages size={14} className="text-gold-500" aria-hidden /> 7 languages · 7 programming languages
          </span>
          <h1 className="mt-5 text-4xl font-semibold leading-tight tracking-tight text-navy-900 sm:text-5xl">
            Originality, verified.
          </h1>
          <p className="mt-5 max-w-xl text-lg leading-8 text-muted">
            Four collaborating AI agents analyse documents and source code, explain every match with evidence, and state
            their limitations openly.
          </p>

          <div className="mt-8 grid gap-3 sm:grid-cols-3">
            {SAMPLES.map((s) => (
              <div key={s.lang} className="rounded-2xl border border-line bg-white p-4 shadow-card">
                <p className="text-xs font-semibold uppercase tracking-wide text-brand-700">{s.lang}</p>
                <p dir={s.dir} className={`mt-2 text-sm leading-7 text-ink ${s.font}`}>
                  {s.text}
                </p>
              </div>
            ))}
          </div>
          <p className="mt-3 text-xs text-muted">The same sentence in three languages: the kind of match cross-lingual analysis is built to find.</p>

          <div className="mt-10 grid gap-4 sm:grid-cols-2">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <div key={title} className="flex gap-4">
                <span className="h-fit rounded-xl bg-brand-50 p-2.5 text-brand-700">
                  <Icon size={20} aria-hidden />
                </span>
                <div>
                  <h2 className="text-sm font-semibold text-navy-900">{title}</h2>
                  <p className="mt-1 text-sm leading-6 text-muted">{text}</p>
                </div>
              </div>
            ))}
          </div>
        </section>
        <section className="lg:pt-6">
          <AuthForm />
        </section>
      </main>
    </div>
  );
}
