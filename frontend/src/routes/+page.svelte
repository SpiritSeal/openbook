<script lang="ts">
  import { fetchPaperText, search, type PaperText, type SearchHit } from '$lib/api';
  import { tick } from 'svelte';

  let query = '';
  let results: SearchHit[] = [];
  let activeIndex = -1;
  let loading = false;
  let contextLoading = false;
  let error: string | null = null;
  let context: PaperText | null = null;
  let highlight: { start: number; end: number } | null = null;
  const contextCache = new Map<string, PaperText>();
  let paragraphElements: (HTMLParagraphElement | undefined)[] = [];
  let renderKey = 0;

  async function runSearch() {
    const trimmed = query.trim();
    if (!trimmed) {
      error = 'Enter a specific question or topic to search.';
      return;
    }
    loading = true;
    error = null;
    try {
      const response = await search(trimmed);
      results = response.results;
      context = null;
      highlight = null;
      if (results.length > 0) {
        activeIndex = 0;
        await openResult(results[0], 0);
      } else {
        activeIndex = -1;
      }
    } catch (err) {
      error = err instanceof Error ? err.message : 'Search failed.';
    } finally {
      loading = false;
    }
  }

  async function openResult(hit: SearchHit, index: number) {
    activeIndex = index;
    const isSamePaper = context?.paper_id === hit.paper_id;
    highlight = hit.range;
    renderKey++;

    if (contextCache.has(hit.paper_id)) {
      contextLoading = false;
      if (!isSamePaper) {
        context = contextCache.get(hit.paper_id) ?? null;
        paragraphElements = [];
      }
    } else {
      contextLoading = true;
      try {
        const data = await fetchPaperText(hit.paper_id);
        contextCache.set(hit.paper_id, data);
        context = data;
        paragraphElements = [];
      } catch (err) {
        error = err instanceof Error ? err.message : 'Failed to load context.';
        context = null;
      } finally {
        contextLoading = false;
      }
    }

    await tick();

    if (highlight) {
      const element = paragraphElements[highlight.start];
      element?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }

  function handleSubmit(event: SubmitEvent) {
    event.preventDefault();
    void runSearch();
  }

  function handleResultsKeydown(event: KeyboardEvent) {
    if (!results.length) {
      return;
    }
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      const next = Math.min(activeIndex + 1, results.length - 1);
      if (next !== activeIndex) {
        void openResult(results[next], next);
      }
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      const prev = Math.max(activeIndex - 1, 0);
      if (prev !== activeIndex) {
        void openResult(results[prev], prev);
      }
    } else if (event.key === 'Enter' && activeIndex >= 0) {
      event.preventDefault();
      void openResult(results[activeIndex], activeIndex);
    }
  }

  function isHighlighted(index: number) {
    return highlight ? index >= highlight.start && index <= highlight.end : false;
  }
</script>

<div class="min-h-screen">
  <header class="border-b border-slate-800 bg-slate-950/80">
    <div class="mx-auto flex max-w-6xl items-center justify-between px-4 py-4">
      <h1 class="text-lg font-semibold tracking-tight text-slate-100">OpenBook Lookup</h1>
      <span class="text-xs uppercase tracking-wide text-slate-400">Exam-ready local search</span>
    </div>
  </header>

  <main class="mx-auto max-w-6xl px-4 py-8">
    <form class="flex flex-col gap-3 sm:flex-row" on:submit={handleSubmit}>
      <label class="sr-only" for="query">Search query</label>
      <input
        id="query"
        class="w-full rounded-md border border-slate-700 bg-slate-900 px-4 py-3 text-base text-slate-100 shadow-sm focus:border-sky-400"
        bind:value={query}
        placeholder="Ask about a paper, concept, or result..."
        type="text"
        required
      />
      <button
        type="submit"
        class="inline-flex items-center justify-center rounded-md bg-sky-500 px-4 py-3 text-sm font-semibold text-white transition hover:bg-sky-400 disabled:opacity-60"
        disabled={loading}
      >
        {#if loading}
          Searching...
        {:else}
          Search
        {/if}
      </button>
    </form>

    {#if error}
      <p class="mt-4 rounded-md border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-200">{error}</p>
    {/if}

    <div class="mt-8 grid gap-6 lg:grid-cols-[minmax(0,360px)_minmax(0,1fr)]">
      <section
        class="rounded-xl border border-slate-800 bg-slate-900/60 shadow-inner"
        tabindex="0"
        on:keydown={handleResultsKeydown}
      >
        <header class="border-b border-slate-800 px-4 py-3">
          <h2 class="text-sm font-semibold uppercase tracking-wide text-slate-300">Top results</h2>
          <p class="text-xs text-slate-500">Showing up to five chunks per query.</p>
        </header>
        <div class="divide-y divide-slate-800 max-h-[calc(70vh-3.5rem)] overflow-y-auto">
          {#if loading}
            <p class="px-4 py-6 text-sm text-slate-400">Running semantic search...</p>
          {:else if results.length === 0}
            <p class="px-4 py-6 text-sm text-slate-500">
              Start by entering a detailed question. Results will appear here with excerpts and scores.
            </p>
          {:else}
            {#each results as hit, index (hit.paper_id + ':' + hit.chunk_index)}
              <button
                type="button"
                class={`block w-full border-l-4 px-4 py-4 text-left transition ${
                  index === activeIndex
                    ? 'border-sky-400 bg-slate-900'
                    : 'border-transparent hover:bg-slate-900/80'
                }`}
                on:click={() => void openResult(hit, index)}
                aria-pressed={index === activeIndex}
              >
                <div class="flex items-center justify-between text-xs text-slate-400">
                  <span class="truncate pr-2">Paper {hit.paper_id}</span>
                  <span>score {hit.score.toFixed(3)}</span>
                </div>
                <p class="mt-1 text-sm font-semibold text-slate-100">{hit.paper_title}</p>
                <p class="mt-3 text-sm text-slate-200 whitespace-pre-line">{hit.excerpt}</p>
                <p class="mt-3 text-xs text-slate-500">Paragraphs {hit.range.start} - {hit.range.end}</p>
              </button>
            {/each}
          {/if}
        </div>
      </section>

      <section class="rounded-xl border border-slate-800 bg-slate-900/60 shadow-inner">
        <header class="border-b border-slate-800 px-4 py-3">
          <h2 class="text-sm font-semibold uppercase tracking-wide text-slate-300">Context</h2>
          {#if results.length === 0}
            <p class="text-xs text-slate-500">Select a result to load its surrounding paragraphs.</p>
          {:else if highlight}
            <p class="text-xs text-slate-500">Highlight covers paragraphs {highlight.start} to {highlight.end}.</p>
          {/if}
        </header>
        <div class="max-h-[70vh] overflow-y-auto px-4 py-4">
          {#if contextLoading}
            <p class="text-sm text-slate-400">Loading context...</p>
          {:else if context}
            <div class="mb-4">
              <h3 class="text-base font-semibold text-slate-100">{context.paper_title}</h3>
              <p class="text-xs text-slate-500">Paper {context.paper_id}</p>
            </div>
            <div class="space-y-3">
              {#each context.paragraphs as paragraph, idx (renderKey + '-' + idx)}
                <p
                  bind:this={paragraphElements[idx]}
                  class={`rounded-md border-l-4 px-3 py-2 text-sm leading-relaxed text-slate-100 whitespace-pre-line ${
                    isHighlighted(idx)
                      ? 'border-sky-400 bg-slate-900'
                      : 'border-slate-800 bg-slate-950'
                  }`}
                >
                  <span class="mr-2 text-xs font-semibold text-slate-500">[{idx}]</span>
                  {paragraph}
                </p>
              {/each}
            </div>
          {:else if activeIndex >= 0}
            <p class="text-sm text-slate-400">No context available for this result.</p>
          {:else}
            <p class="text-sm text-slate-500">Run a search to load relevant excerpts.</p>
          {/if}
        </div>
      </section>
    </div>
  </main>
</div>

