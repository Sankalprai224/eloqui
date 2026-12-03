<script>
  let { name, size = 22 } = $props();
  const PATHS = {
    chat: "M21 12a8 8 0 0 1-8 8H4l2-3a8 8 0 1 1 15-5Z",
    progress: "M4 20V10M10 20V4M16 20v-7M22 20H2",
    mistakes: "M9 12l2 2 4-5M12 3l8 3v6c0 5-3.5 8-8 9-4.500-1-8-4-8-9V6Z",
    settings: "M4 7h10M18 7h2M4 17h2M10 17h10M16 5v4M8 15v4",
    mic: "M12 3a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3ZM5 11a7 7 0 0 0 14 0M12 18v3M8 21h8",
    wave: "M3 10v4M7 6v12M11 3v18M15 8v8M19 10v4",
    send: "M12 19V5M6 11l6-6 6 6",
    stop: "M7 7h10v10H7Z",
    pause: "M9 6v12M15 6v12",
    play: "M8 5l11 7-11 7Z",
    close: "M6 6l12 12M18 6 6 18",
    copy: "M9 9h11v11H9ZM5 15H4V4h11v1",
    check: "M5 13l4 4L19 7",
    plus: "M12 5v14M5 12h14",
    down: "M12 5v14M6 13l6 6 6-6",
    chevron: "M7 10l5 5 5-5",
    refresh: "M20 11a8 8 0 1 0-2 6M20 5v6h-6",
    history: "M4 12a8 8 0 1 0 2.5-5.8M4 5v4h4M12 8v5l3 2",
    flame: "M12 3c1 4 6 5 6 11a6 6 0 0 1-12 0c0-3 2-4 2-7 2 1 3 2 3 4 1-2 2-4 1-8Z",
  };
</script>

<svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
  stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d={PATHS[name]} /></svg>
