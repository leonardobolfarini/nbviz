import { MainLayout } from "@/src/layouts/MainLayout";
import {
  ArrowRight,
  BookBookmark,
  ChartBar,
  ClockCountdown,
  Database,
  GithubLogo,
  Info,
  LockKey,
  Network,
  Package,
  Stack,
} from "@phosphor-icons/react/dist/ssr";
import Head from "next/head";
import Link from "next/link";
const features = [
  [
    "Mesclar ou formatar bases",
    "Formate uma base ou combine Scopus, Web of Science e OpenAlex, removendo duplicatas.",
    "/mesclagem",
    Database,
    "blue",
  ],
  [
    "Fusão de Arquivos",
    "Una vários arquivos exportados da mesma base quando houver limites de registros por exportação.",
    "/unificar",
    Stack,
    "orange",
  ],
  [
    "Tesauro de Autores e Palavras-chave",
    "Padronize nomes de autores e palavras-chave usando arquivos de tesauro.",
    "/tesauro",
    BookBookmark,
    "blue",
  ],
  [
    "Análises Estatísticas",
    "Gere gráficos de barras e linhas para observar distribuições e tendências das publicações.",
    "/analises",
    ChartBar,
    "green",
  ],
  [
    "Redes de Coautoria",
    "Visualize conexões entre pesquisadores e identifique padrões de colaboração científica.",
    "/redes",
    Network,
    "purple",
  ],
] as const;
const colors = {
  blue: "border-blue-100 bg-blue-50 text-blue-600",
  orange: "border-orange-100 bg-orange-50 text-orange-600",
  green: "border-green-100 bg-green-50 text-green-600",
  purple: "border-purple-100 bg-purple-50 text-purple-600",
};
const accents = {
  blue: "bg-blue-500",
  orange: "bg-orange-500",
  green: "bg-green-500",
  purple: "bg-purple-500",
};
export default function Home() {
  return (
    <MainLayout>
      <Head>
        <title>NBVIZ | Sobre</title>
        <meta name="description" content="Visão geral do NBVIZ" />
      </Head>
      <div className="mx-auto flex max-w-7xl flex-col gap-8">
        <section className="grid gap-8 rounded-xl border border-slate-200 bg-white p-8 shadow-sm lg:grid-cols-[240px_1fr] lg:items-center lg:px-14">
          <div className="flex justify-center">
            <div className="rounded-2xl border border-blue-100 bg-blue-50 p-8 text-blue-600">
              <BookBookmark size={130} weight="duotone" />
            </div>
          </div>
          <div>
            <div className="mb-2 flex items-center gap-2 text-blue-600">
              <Info size={24} />
              <span className="text-sm font-semibold uppercase tracking-wide">
                Sobre o software
              </span>
            </div>
            <h1 className="text-4xl font-bold tracking-tight text-slate-800">
              NBVIZ
            </h1>
            <p className="mt-2 text-xl font-semibold text-blue-600">
              Ferramenta para combinação e análise bibliométrica
            </p>
            <h2 className="mt-7 text-xl font-semibold text-slate-800">
              O que é?
            </h2>
            <p className="mt-2 max-w-3xl leading-7 text-slate-600">
              O NBVIZ é uma solução integrada para combinar bases de dados
              bibliográficos e gerar análises estatísticas e redes de coautoria,
              apoiando pesquisas científicas com rigor e eficiência.
            </p>
          </div>
        </section>
        <section>
          <h2 className="mb-4 text-2xl font-semibold text-slate-800">
            Acesso e processamento
          </h2>
          <div className="grid gap-4 md:grid-cols-2">
            <article className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="flex items-center gap-3 text-blue-600">
                <span className="flex size-11 items-center justify-center rounded-full bg-blue-50">
                  <LockKey size={24} weight="duotone" />
                </span>
                <h3 className="text-lg font-semibold text-slate-800">
                  Login para mesclagens
                </h3>
              </div>
              <p className="mt-4 leading-7 text-slate-600">
                É necessário criar uma conta e entrar no NBVIZ para enviar uma
                mesclagem. Isso associa os resultados ao seu perfil e mantém os
                arquivos disponíveis apenas para a sua consulta.
              </p>
            </article>
            <article className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="flex items-center gap-3 text-emerald-600">
                <span className="flex size-11 items-center justify-center rounded-full bg-emerald-50">
                  <ClockCountdown size={24} weight="duotone" />
                </span>
                <h3 className="text-lg font-semibold text-slate-800">
                  Mesclagem em segundo plano
                </h3>
              </div>
              <p className="mt-4 leading-7 text-slate-600">
                Após o envio, a mesclagem é adicionada a uma fila e processada
                em segundo plano. Você pode continuar navegando e acompanhar o
                status, os arquivos para download e o diagrama de Venn em Meu
                Perfil.
              </p>
            </article>
          </div>
        </section>
        <section>
          <h2 className="mb-4 text-2xl font-semibold text-slate-800">
            Funcionalidades principais
          </h2>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {features.map(([title, text, href, Icon, color]) => (
              <Link
                key={title}
                href={href}
                className="group flex min-h-64 flex-col rounded-xl border border-slate-200 bg-white p-6 shadow-sm transition hover:-translate-y-1 hover:shadow-md"
              >
                <div
                  className={`mb-5 flex h-16 w-16 items-center justify-center rounded-full border ${colors[color]}`}
                >
                  <Icon size={34} weight="duotone" />
                </div>
                <h3 className="text-lg font-semibold text-slate-800">
                  {title}
                </h3>
                <div className={`my-3 h-0.5 w-16 ${accents[color]}`} />
                <p className="text-sm leading-6 text-slate-600">{text}</p>
                <ArrowRight
                  className="mt-auto self-end text-slate-400 transition group-hover:translate-x-1 group-hover:text-blue-600"
                  size={24}
                />
              </Link>
            ))}
          </div>
        </section>
        <section>
          <h2 className="mb-4 text-2xl font-semibold text-slate-800">
            Como usar
          </h2>
          <div className="grid gap-4 lg:grid-cols-4">
            {(
              [
                [
                  "1",
                  "Mesclagem",
                  "Selecione uma ou mais fontes entre Scopus, Web of Science e OpenAlex.",
                  "blue",
                ],
                [
                  "2",
                  "Unificação",
                  "Escolha uma base e adicione quantos arquivos quiser para contornar limites de exportação.",
                  "orange",
                ],
                [
                  "3",
                  "Redes de coautoria",
                  "Envie uma base, configure a rede e explore as conexões entre pesquisadores.",
                  "purple",
                ],
                [
                  "4",
                  "Análises estatísticas",
                  "Visualize gráficos de barras e linhas para analisar suas publicações.",
                  "green",
                ],
              ] as const
            ).map(([number, title, text, color]) => (
              <div
                key={number}
                className={`rounded-xl border p-5 ${colors[color]}`}
              >
                <div className="flex items-start gap-2">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-current bg-white text-lg font-bold">
                    {number}
                  </span>
                  <div>
                    <h3 className="font-semibold text-slate-800">{title}</h3>
                  </div>
                </div>
                <p className="mt-2 text-sm leading-6 text-slate-600">{text}</p>
              </div>
            ))}
          </div>
        </section>
        <section>
          <h2 className="mb-4 text-2xl font-semibold text-slate-800">
            Projeto e biblioteca
          </h2>
          <div className="grid gap-4 md:grid-cols-2">
            <a
              href="https://pypi.org/project/nbviz-scientometric-tools/"
              target="_blank"
              rel="noreferrer"
              className="group flex items-center gap-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm transition hover:-translate-y-1 hover:shadow-md"
            >
              <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full border border-blue-100 bg-blue-50 text-blue-600">
                <Package size={30} weight="duotone" />
              </span>
              <span>
                <span className="block text-lg font-semibold text-slate-800">
                  Biblioteca Python
                </span>
                <span className="mt-1 block text-sm leading-6 text-slate-600">
                  Instale e use o nbviz-scientometric-tools diretamente nos seus
                  projetos.
                </span>
                <span className="mt-3 block text-sm font-semibold text-blue-600 group-hover:underline">
                  Ver no PyPI →
                </span>
              </span>
            </a>
            <a
              href="https://github.com/leonardobolfarini/nbviz"
              target="_blank"
              rel="noreferrer"
              className="group flex items-center gap-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm transition hover:-translate-y-1 hover:shadow-md"
            >
              <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full border border-slate-200 bg-slate-100 text-slate-700">
                <GithubLogo size={30} weight="duotone" />
              </span>
              <span>
                <span className="block text-lg font-semibold text-slate-800">
                  Código-fonte
                </span>
                <span className="mt-1 block text-sm leading-6 text-slate-600">
                  Consulte o repositório, acompanhe o desenvolvimento e
                  contribua com o projeto.
                </span>
                <span className="mt-3 block text-sm font-semibold text-slate-700 group-hover:underline">
                  Ver no GitHub →
                </span>
              </span>
            </a>
          </div>
        </section>
      </div>
    </MainLayout>
  );
}
