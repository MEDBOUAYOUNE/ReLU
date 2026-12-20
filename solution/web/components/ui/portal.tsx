"use client";

import { createContext, useContext } from "react";

// Where popovers, tooltips and dialogs are mounted. Default: <body>. /design uses it to keep them inside a light or dark panel.
const PortalContext = createContext<HTMLElement | null>(null);

export const PortalProvider = PortalContext.Provider;
export const usePortalContainer = () => useContext(PortalContext) ?? undefined;
