import {
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";

import { IconChevronRight } from "../../icons";
import "./Menu.css";

export type MenuOption = {
  value: string;
  label: ReactNode;
  lang?: string;
  icon?: ReactNode;
  disabled?: boolean;
  selected?: boolean;
  pinned?: boolean;
  submenu?: readonly MenuOption[];
};

export type MenuTriggerProps = {
  role: "combobox";
  "aria-haspopup": "listbox" | "menu";
  "aria-expanded": boolean;
  "aria-controls": string | undefined;
  "aria-activedescendant": string | undefined;
  onClick: () => void;
  onKeyDown: (event: KeyboardEvent<HTMLButtonElement>) => void;
  onKeyUp: (event: KeyboardEvent<HTMLButtonElement>) => void;
};

type MenuProps = {
  label: string;
  options: readonly MenuOption[];
  value?: string;
  onSelect: (value: string) => void;
  renderTrigger: (props: MenuTriggerProps) => ReactNode;
  align?: "left" | "right";
  placement?: "down" | "up";
  selectable?: boolean;
  portal?: boolean;
};

const TYPE_AHEAD_MS = 700;
const MAX_MENU_HEIGHT = 200;
const VIEWPORT_PAD = 12;
const FLIP_BELOW_THRESHOLD = 140;

// Menú desplegable compartido: patrón «select-only combobox» de WAI-ARIA. El foco no sale del
// disparador; la opción resaltada se señala con `aria-activedescendant` (D-05).
export function Menu({
  label,
  options,
  value,
  onSelect,
  renderTrigger,
  align = "left",
  placement = "down",
  selectable = true,
  portal = false,
}: MenuProps) {
  const id = useId();
  const listId = `${id}-list`;
  const optionId = (index: number) => `${id}-option-${index}`;
  const wrapperRef = useRef<HTMLDivElement>(null);
  const menuRef = useRef<HTMLUListElement>(null);
  const [open, setOpen] = useState(false);
  const [shown, setShown] = useState(false);
  const [active, setActive] = useState(-1);
  const [openSubIndex, setOpenSubIndex] = useState<number | null>(null);
  const [subActive, setSubActive] = useState(-1);
  const [layout, setLayout] = useState<{
    openUp: boolean;
    maxHeight?: number;
    style?: CSSProperties;
  }>({
    openUp: placement === "up",
  });
  const typed = useRef({ text: "", timer: 0 });
  const selected = options.findIndex((option) => option.value === value);
  const last = options.length - 1;
  const hasAnySubmenu = options.some((option) => Boolean(option.submenu));
  const popupRole = hasAnySubmenu ? "menu" : "listbox";
  const itemRole = hasAnySubmenu ? "menuitem" : "option";
  const openSubOptions =
    openSubIndex !== null ? (options[openSubIndex]?.submenu ?? null) : null;

  useLayoutEffect(() => {
    if (!open) {
      setLayout({ openUp: placement === "up" });
      return;
    }
    function updateLayout() {
      const el = wrapperRef.current;
      const viewportH = window.innerHeight;
      if (!el || viewportH <= 0) {
        setLayout({ openUp: placement === "up" });
        return;
      }
      const rect = el.getBoundingClientRect();
      if (rect.height <= 0 && rect.width <= 0) {
        setLayout({ openUp: placement === "up" });
        return;
      }
      const spaceBelow = Math.max(0, viewportH - rect.bottom - VIEWPORT_PAD);
      const spaceAbove = Math.max(0, rect.top - VIEWPORT_PAD);
      const openUp =
        placement === "up" || (spaceBelow < FLIP_BELOW_THRESHOLD && spaceAbove > spaceBelow);
      const available = openUp ? spaceAbove : spaceBelow;
      const maxHeight = Math.min(MAX_MENU_HEIGHT, Math.floor(available));
      const style: CSSProperties | undefined = portal
        ? {
            position: "fixed",
            margin: 0,
            minWidth: 0,
            width: "max-content",
            maxWidth: "calc(100vw - 16px)",
            maxHeight,
            ...(openUp
              ? { top: "auto", bottom: Math.max(VIEWPORT_PAD, viewportH - rect.top + 4) }
              : { top: rect.bottom + 4, bottom: "auto" }),
            ...(align === "right"
              ? { left: "auto", right: Math.max(VIEWPORT_PAD, window.innerWidth - rect.right) }
              : { left: Math.max(VIEWPORT_PAD, rect.left), right: "auto" }),
          }
        : undefined;
      setLayout({ openUp, maxHeight, style });
    }
    updateLayout();
    window.addEventListener("resize", updateLayout);
    window.addEventListener("scroll", updateLayout, true);
    return () => {
      window.removeEventListener("resize", updateLayout);
      window.removeEventListener("scroll", updateLayout, true);
    };
  }, [align, open, placement, portal]);

  useEffect(() => {
    if (!open) {
      setShown(false);
      setOpenSubIndex(null);
      setSubActive(-1);
      return;
    }
    const frame = requestAnimationFrame(() => setShown(true));
    return () => cancelAnimationFrame(frame);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    function closeOutside(event: MouseEvent) {
      const target = event.target as Node;
      if (!wrapperRef.current?.contains(target) && !menuRef.current?.contains(target)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", closeOutside);
    return () => document.removeEventListener("mousedown", closeOutside);
  }, [open]);

  function openMenu(initialActive = options.length === 0 ? -1 : Math.max(selected, 0)) {
    setActive(options.length === 0 ? -1 : initialActive);
    setOpen(true);
  }

  function firstEnabledIndex(list: readonly MenuOption[]): number {
    return list.findIndex((opt) => !opt.disabled);
  }

  function moveEnabled(list: readonly MenuOption[], from: number, step: 1 | -1): number {
    if (list.length === 0) return -1;
    let next = from;
    for (let i = 0; i < list.length; i += 1) {
      const candidate = next + step;
      if (candidate < 0 || candidate >= list.length) return from;
      next = candidate;
      if (!list[next].disabled) return next;
    }
    return from;
  }

  function choose(index: number) {
    if (index < 0 || options[index].disabled) return;
    if (options[index].submenu) {
      setOpenSubIndex(index);
      setSubActive(firstEnabledIndex(options[index].submenu!));
      return;
    }
    onSelect(options[index].value);
    setOpen(false);
  }

  function chooseSub(index: number) {
    if (!openSubOptions || index < 0 || openSubOptions[index].disabled) return;
    onSelect(openSubOptions[index].value);
    setOpen(false);
  }

  // Escribir letras salta a la siguiente opción que empiece por ellas; una pausa las olvida.
  function typeAhead(key: string, from: number): number {
    window.clearTimeout(typed.current.timer);
    typed.current.text += key.toLowerCase();
    typed.current.timer = window.setTimeout(() => (typed.current.text = ""), TYPE_AHEAD_MS);
    const text = typed.current.text;
    const prefix = [...text].every((letter) => letter === text[0]) ? text[0] : text;
    const start = prefix.length === 1 ? from + 1 : from;
    for (let step = 0; step < options.length; step += 1) {
      const index = (((start + step) % options.length) + options.length) % options.length;
      const option = options[index];
      const label = typeof option.label === "string" ? option.label : option.value;
      if (label.toLowerCase().startsWith(prefix)) return index;
    }
    return -1;
  }

  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    const isText =
      event.key.length === 1 &&
      event.key !== " " &&
      !event.ctrlKey &&
      !event.metaKey &&
      !event.altKey;
    if (isText) {
      event.preventDefault();
      const match = typeAhead(event.key, open ? active : selected);
      if (!open) setOpen(true);
      if (match >= 0) setActive(match);
      else if (!open) setActive(options.length === 0 ? -1 : Math.max(selected, 0));
      return;
    }
    if (!open) {
      if (["ArrowDown", "ArrowUp", "Enter", " "].includes(event.key)) {
        event.preventDefault();
        openMenu(selectable ? Math.max(selected, 0) : 0);
      }
      return;
    }
    if (openSubOptions) {
      switch (event.key) {
        case "ArrowDown":
          setSubActive(moveEnabled(openSubOptions, subActive, 1));
          break;
        case "ArrowUp":
          setSubActive(
            subActive < 0 ? openSubOptions.length - 1 : moveEnabled(openSubOptions, subActive, -1),
          );
          break;
        case "Home":
          setSubActive(firstEnabledIndex(openSubOptions));
          break;
        case "End":
          for (let i = openSubOptions.length - 1; i >= 0; i -= 1) {
            if (!openSubOptions[i].disabled) {
              setSubActive(i);
              break;
            }
          }
          break;
        case "ArrowLeft":
          setOpenSubIndex(null);
          setSubActive(-1);
          break;
        case "Enter":
        case " ":
          chooseSub(subActive);
          break;
        case "Escape":
          setOpen(false);
          break;
        default:
          return;
      }
      event.preventDefault();
      return;
    }
    switch (event.key) {
      case "ArrowDown":
        setActive(Math.min(last, active + 1));
        break;
      case "ArrowUp":
        setActive(active < 0 ? last : Math.max(0, active - 1));
        break;
      case "ArrowRight":
        if (active >= 0 && options[active]?.submenu) {
          setOpenSubIndex(active);
          setSubActive(firstEnabledIndex(options[active].submenu!));
          break;
        }
        return;
      case "Home":
        setActive(options.length === 0 ? -1 : 0);
        break;
      case "End":
        setActive(last);
        break;
      case "Enter":
      case " ":
        choose(active);
        break;
      case "Escape":
        setOpen(false);
        break;
      default:
        return;
    }
    event.preventDefault();
  }

  return (
    <div
      ref={wrapperRef}
      className="select"
      onBlur={(event) => {
        const target = event.relatedTarget as Node | null;
        if (!wrapperRef.current?.contains(target) && !menuRef.current?.contains(target)) {
          setOpen(false);
        }
      }}
    >
      {renderTrigger({
        role: "combobox",
        "aria-haspopup": popupRole,
        "aria-expanded": open,
        "aria-controls": open ? listId : undefined,
        "aria-activedescendant": open && active >= 0 ? optionId(active) : undefined,
        onClick: () => (open ? setOpen(false) : openMenu(selectable ? Math.max(selected, 0) : -1)),
        onKeyDown: handleKeyDown,
        // El espacio activa el botón al soltarlo; ya se atendió al pulsarlo.
        onKeyUp: (event) => {
          if (event.key === " ") event.preventDefault();
        },
      })}
      {open &&
        (() => {
          const menuNode = (
            <ul
              ref={menuRef}
              id={listId}
              role={popupRole}
              aria-label={label}
              style={
                layout.style ??
                (layout.maxHeight === undefined ? undefined : { maxHeight: layout.maxHeight })
              }
              className={[
                "menu",
                shown && "open",
                align === "right" && "menu-right",
                layout.openUp && "menu-up",
              ]
                .filter(Boolean)
                .join(" ")}
              onMouseLeave={() => {
                if (!selectable) setActive(-1);
              }}
            >
              {options.map((option, index) => {
                const hasSubmenu = Boolean(option.submenu);
                const subOpen = openSubIndex === index;
                return (
                  <li
                    key={option.value}
                    id={optionId(index)}
                    role={itemRole}
                    lang={option.lang}
                    aria-selected={
                      itemRole === "option"
                        ? selectable
                          ? index === selected
                          : Boolean(option.selected)
                        : undefined
                    }
                    aria-disabled={option.disabled || undefined}
                    aria-haspopup={hasSubmenu ? "menu" : undefined}
                    aria-expanded={hasSubmenu ? subOpen : undefined}
                    className={["option", index === active && "highlight"].filter(Boolean).join(" ")}
                    onMouseDown={(event) => event.preventDefault()}
                    onMouseEnter={() => {
                      if (option.disabled) return;
                      setActive(index);
                      if (hasSubmenu) {
                        setOpenSubIndex(index);
                        setSubActive(-1);
                      } else {
                        setOpenSubIndex(null);
                        setSubActive(-1);
                      }
                    }}
                    onClick={() => choose(index)}
                  >
                    {selectable ? <IconChevronRight className="option-check" /> : option.icon}
                    <span className="option-label">{option.label}</span>
                    {hasSubmenu ? <IconChevronRight className="submenu-chevron" /> : null}
                  </li>
                );
              })}
            </ul>
          );
          const scrollableSubs = openSubOptions
            ? openSubOptions
                .map((sub, subIdx) => ({ sub, subIdx }))
                .filter(({ sub }) => !sub.pinned)
            : [];
          const pinnedSubs = openSubOptions
            ? openSubOptions
                .map((sub, subIdx) => ({ sub, subIdx }))
                .filter(({ sub }) => sub.pinned)
            : [];
          const renderSubOption = ({ sub, subIdx }: { sub: MenuOption; subIdx: number }) => (
            <li
              key={sub.value}
              id={`${id}-sub-option-${subIdx}`}
              role={sub.selected !== undefined ? "menuitemradio" : "menuitem"}
              aria-checked={sub.selected !== undefined ? Boolean(sub.selected) : undefined}
              aria-disabled={sub.disabled || undefined}
              className={["option", subIdx === subActive && "highlight"].filter(Boolean).join(" ")}
              onMouseDown={(event) => event.preventDefault()}
              onMouseEnter={() => {
                if (!sub.disabled) setSubActive(subIdx);
              }}
              onClick={() => chooseSub(subIdx)}
            >
              {sub.icon}
              <span className="option-label">{sub.label}</span>
            </li>
          );
          const submenuNode =
            openSubOptions && openSubIndex !== null ? (
              <ul
                role="menu"
                aria-label={
                  typeof options[openSubIndex].label === "string"
                    ? options[openSubIndex].label
                    : options[openSubIndex].value
                }
                className={["menu submenu", shown && "open", layout.openUp && "menu-up"]
                  .filter(Boolean)
                  .join(" ")}
              >
                {scrollableSubs.length > 0 ? (
                  <div role="presentation" className="submenu-scroll">
                    {scrollableSubs.map(renderSubOption)}
                  </div>
                ) : null}
                {pinnedSubs.length > 0 ? (
                  <div
                    role="presentation"
                    className={
                      scrollableSubs.length > 0
                        ? "submenu-footer has-divider"
                        : "submenu-footer"
                    }
                  >
                    {pinnedSubs.map(renderSubOption)}
                  </div>
                ) : null}
              </ul>
            ) : null;
          return (
            <>
              {portal ? createPortal(menuNode, document.body) : menuNode}
              {submenuNode}
            </>
          );
        })()}
    </div>
  );
}
