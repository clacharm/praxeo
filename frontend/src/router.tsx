import { lazy } from "react";
import { createBrowserRouter, type RouteObject } from "react-router";

import { AppShell } from "./components/layout/AppShell";

const HomePage = lazy(() => import("./pages/HomePage"));
const NotFoundPage = lazy(() => import("./pages/NotFoundPage"));
const ReferentialPage = lazy(() => import("./pages/ReferentialPage"));
const StudentsPage = lazy(() => import("./pages/StudentsPage"));

export const routes: RouteObject[] = [
  {
    path: "/",
    element: <AppShell />,
    children: [
      { index: true, element: <HomePage /> },
      { path: "referentiel", element: <ReferentialPage /> },
      { path: "etudiants", element: <StudentsPage /> },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
];

export const router = createBrowserRouter(routes);
