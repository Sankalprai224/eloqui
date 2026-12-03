import { mount } from "svelte";
import App from "./App.svelte";
import "./lib/theme.css";

if (import.meta.env.DEV && !window.shell) await import("./lib/mock.js");
mount(App, { target: document.body });
