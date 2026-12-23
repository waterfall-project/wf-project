// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The focus a surface gives back as it closes opens no tooltip on the control that takes it
 * (US-4810, #6089): each surface of `ui/`, by each way it closes, whether Radix gives the focus
 * back or the caller does. An arrival of the keyboard opens the tooltip as ever.
 */
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { type ReactNode, useRef, useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { CommandTooltip } from "@/components/commands/command-tooltip";
import { CATALOGUES } from "@/i18n/catalogues";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogTitle,
} from "./alert-dialog";
import { Button } from "./button";
import {
  ContextMenu,
  ContextMenuContent,
  ContextMenuItem,
  ContextMenuTrigger,
} from "./context-menu";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "./dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "./dropdown-menu";
import { givingFocusBack, isFocusGivenBack } from "./focus-return";
import { Popover, PopoverContent, PopoverTrigger } from "./popover";
import { Sheet, SheetClose, SheetContent, SheetDescription, SheetTitle } from "./sheet";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "./tooltip";

const HELP = "Ouvre la surface.";

/** The surfaces a caller opens from its command and gives the focus back to it itself. */
const CALLED = {
  dialog: ({ onClose, onCloseAutoFocus }) => (
    <Dialog open onOpenChange={onClose}>
      <DialogContent onCloseAutoFocus={onCloseAutoFocus}>
        <DialogTitle>Surface</DialogTitle>
        <DialogDescription>Une surface.</DialogDescription>
        <Button onClick={onClose}>Fermer</Button>
      </DialogContent>
    </Dialog>
  ),
  alertDialog: ({ onClose, onCloseAutoFocus }) => (
    <AlertDialog open onOpenChange={onClose}>
      <AlertDialogContent onCloseAutoFocus={onCloseAutoFocus}>
        <AlertDialogTitle>Surface</AlertDialogTitle>
        <AlertDialogDescription>Une surface.</AlertDialogDescription>
        <AlertDialogCancel>Fermer</AlertDialogCancel>
        <AlertDialogAction>Confirmer</AlertDialogAction>
      </AlertDialogContent>
    </AlertDialog>
  ),
  sheet: ({ onClose, onCloseAutoFocus }) => (
    <Sheet open onOpenChange={onClose}>
      <SheetContent onCloseAutoFocus={onCloseAutoFocus}>
        <SheetTitle>Surface</SheetTitle>
        <SheetDescription>Une surface.</SheetDescription>
        <SheetClose asChild>
          <Button>Fermer</Button>
        </SheetClose>
      </SheetContent>
    </Sheet>
  ),
} satisfies Record<
  string,
  (props: {
    readonly onClose: () => void;
    readonly onCloseAutoFocus: (event: Event) => void;
  }) => ReactNode
>;

/** A command with its tooltip, which opens a surface and takes the focus back from it. */
function Command({ surface }: { readonly surface: keyof typeof CALLED }) {
  const [open, setOpen] = useState(false);
  const command = useRef<HTMLButtonElement>(null);
  const Surface = CALLED[surface];
  return (
    <>
      <CommandTooltip label="Ouvrir" help={HELP}>
        <Button
          ref={command}
          onClick={() => {
            setOpen(true);
          }}
        >
          Ouvrir
        </Button>
      </CommandTooltip>
      {open ? (
        <Surface
          onClose={() => {
            setOpen(false);
          }}
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            command.current?.focus();
          }}
        />
      ) : null}
    </>
  );
}

/** Render commands before another control, the tooltips under one provider, as the shell does. */
function show(children: ReactNode) {
  render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <TooltipProvider>
        {children}
        <Button>Autre</Button>
      </TooltipProvider>
    </NextIntlClientProvider>,
  );
}

/** Reach the first command by the keyboard, close its tooltip, and press it; gives it back. */
async function openByKeyboard(name = "Ouvrir"): Promise<HTMLElement> {
  await userEvent.tab();
  const command = screen.getByRole("button", { name });
  expect(command).toHaveFocus();
  expect(screen.getByRole("tooltip")).toBeInTheDocument();
  await userEvent.keyboard("{Escape}{Enter}");
  return command;
}

/** Wait for the surface to have given the focus back, which Radix does in a task of its own. */
async function closed() {
  await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
}

/** The command holds the focus without its tooltip, which a later arrival of the keyboard opens. */
async function expectGivenBack(command: HTMLElement) {
  await closed();
  expect(command).toHaveFocus();
  expect(screen.queryByRole("tooltip")).toBeNull();
  await userEvent.tab();
  expect(command).not.toHaveFocus();
  await userEvent.tab({ shift: true });
  expect(command).toHaveFocus();
  expect(await screen.findByRole("tooltip")).toBeInTheDocument();
}

/** A menu under a command with a tooltip. */
function Menu() {
  return (
    <DropdownMenu>
      <CommandTooltip label="Ouvrir" help={HELP}>
        <DropdownMenuTrigger asChild>
          <Button>Ouvrir</Button>
        </DropdownMenuTrigger>
      </CommandTooltip>
      <DropdownMenuContent>
        <DropdownMenuItem>Une entrée</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

describe("the focus a surface gives back as it closes", () => {
  it.each(["dialog", "alertDialog", "sheet"] as const)(
    "opens no tooltip on the command its caller gives it back to, closed by its button: %s [US-4810]",
    async (surface) => {
      show(<Command surface={surface} />);
      const command = await openByKeyboard();
      await userEvent.click(await screen.findByRole("button", { name: "Fermer" }));
      await expectGivenBack(command);
    },
  );

  it.each(["dialog", "alertDialog", "sheet"] as const)(
    "opens no tooltip on the command its caller gives it back to, closed by Escape: %s [US-4810]",
    async (surface) => {
      show(<Command surface={surface} />);
      const command = await openByKeyboard();
      await screen.findByRole("button", { name: "Fermer" });
      await userEvent.keyboard("{Escape}");
      await expectGivenBack(command);
    },
  );

  it.each(["dialog", "sheet"] as const)(
    "opens no tooltip on the command its caller gives it back to, closed by a press outside: %s [US-4810]",
    async (surface) => {
      show(<Command surface={surface} />);
      const command = await openByKeyboard();
      await screen.findByRole("dialog");
      // Radix listens to a press outside from the task after, and closes a dialog on its click; the
      // body takes no pointer behind a modal surface, which `userEvent` refuses to press.
      await closed();
      fireEvent.pointerDown(document.body, { button: 0 });
      fireEvent.click(document.body);
      await waitFor(() => {
        expect(screen.queryByRole("dialog")).toBeNull();
      });
      await expectGivenBack(command);
    },
  );

  it("opens no tooltip on the trigger of a menu whose entry was chosen [US-4810]", async () => {
    show(<Menu />);
    const command = await openByKeyboard();
    await userEvent.click(await screen.findByRole("menuitem", { name: "Une entrée" }));
    await expectGivenBack(command);
  });

  it("opens no tooltip on the button a caller gives the focus of a popover back to [US-4810]", async () => {
    const button: { current: HTMLButtonElement | null } = { current: null };
    show(
      <Popover>
        <CommandTooltip label="Ouvrir" help={HELP}>
          <PopoverTrigger asChild>
            <Button ref={button}>Ouvrir</Button>
          </PopoverTrigger>
        </CommandTooltip>
        <PopoverContent
          aria-label="Surface"
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            button.current?.focus();
          }}
        >
          <Button>Dedans</Button>
        </PopoverContent>
      </Popover>,
    );
    const command = await openByKeyboard();
    await screen.findByRole("dialog", { name: "Surface" });
    await userEvent.keyboard("{Escape}");
    await expectGivenBack(command);
  });

  it("opens no tooltip on the control of the area of a context menu that held the focus [US-4810]", async () => {
    show(
      <ContextMenu>
        <ContextMenuTrigger asChild>
          <div>
            <CommandTooltip label="Ouvrir" help={HELP}>
              <Button>Ouvrir</Button>
            </CommandTooltip>
          </div>
        </ContextMenuTrigger>
        <ContextMenuContent aria-label="Menu">
          <ContextMenuItem>Une entrée</ContextMenuItem>
        </ContextMenuContent>
      </ContextMenu>,
    );
    await userEvent.tab();
    await userEvent.keyboard("{Escape}");
    const command = screen.getByRole("button", { name: "Ouvrir" });
    fireEvent.contextMenu(command, { clientX: 10, clientY: 10 });
    await screen.findByRole("menu", { name: "Menu" });
    await userEvent.keyboard("{Escape}");
    await expectGivenBack(command);
  });

  it("opens no tooltip that is not a command's, as an entry of the rail has [US-4810]", async () => {
    show(
      <DropdownMenu>
        <Tooltip>
          <TooltipTrigger asChild>
            <DropdownMenuTrigger asChild>
              <Button>Ouvrir</Button>
            </DropdownMenuTrigger>
          </TooltipTrigger>
          <TooltipContent>Le projet</TooltipContent>
        </Tooltip>
        <DropdownMenuContent>
          <DropdownMenuItem>Une entrée</DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>,
    );
    const command = await openByKeyboard();
    await screen.findByRole("menu");
    await userEvent.keyboard("{Escape}");
    await expectGivenBack(command);
  });

  it("leaves the tooltip to the arrival of the keyboard after a menu left by a press outside, which gives nothing back [US-4810]", async () => {
    show(<Menu />);
    const command = await openByKeyboard();
    await screen.findByRole("menu");
    await userEvent.click(document.body);
    await waitFor(() => {
      expect(screen.queryByRole("menu")).toBeNull();
    });
    await closed();
    expect(command).not.toHaveFocus();
    expect(screen.queryByRole("tooltip")).toBeNull();
    await userEvent.tab();
    expect(command).toHaveFocus();
    expect(await screen.findByRole("tooltip")).toBeInTheDocument();
  });

  it("is told to the caller's own return, and forgotten as the task ends, given back or not [US-4810]", async () => {
    const own = vi.fn(() => {
      expect(isFocusGivenBack()).toBe(true);
    });
    expect(isFocusGivenBack()).toBe(false);
    givingFocusBack(own)(new Event("close"));
    expect(own).toHaveBeenCalledOnce();
    // Radix gives its own back after the caller, in the same task.
    expect(isFocusGivenBack()).toBe(true);
    await Promise.resolve();
    expect(isFocusGivenBack()).toBe(false);
  });
});
