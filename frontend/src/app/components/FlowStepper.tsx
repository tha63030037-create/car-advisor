"use client";

import React from "react";
import Link from "next/link";

const STEPS = [
  { n: 1 as const, label: "ตอบ 5 ข้อ", href: "/advisor" },
  { n: 2 as const, label: "จัดอันดับ (AI)", href: "/advisor" },
  { n: 3 as const, label: "เทียบรถ (AI)", href: "/compare" },
  { n: 4 as const, label: "เลือกรถ & โชว์รูม", href: null },
];

export function FlowStepper({
  active,
  onStepClick,
  chatHref = "/chat",
}: {
  active: 1 | 2 | 3 | 4;
  onStepClick?: (step: 1 | 2 | 3 | 4) => void;
  chatHref?: string;
}) {
  return (
    <div className="flow-stepper no-print" role="navigation" aria-label="ขั้นตอนการแนะนำรถ">
      <ol className="fs-list">
        {STEPS.map((s) => {
          const state = s.n < active ? "done" : s.n === active ? "now" : "todo";
          const canClick = s.n < active && (!!onStepClick || !!s.href);
          const inner = (
            <>
              <span className="fs-num num">{s.n < active ? "✓" : s.n}</span>
              <span className="fs-lbl">{s.label}</span>
            </>
          );
          return (
            <li key={s.n} className={`fs-item ${state}`}>
              {canClick && onStepClick && (s.n === 1 || s.n === 2) ? (
                <button type="button" className="fs-btn" onClick={() => onStepClick(s.n)}>
                  {inner}
                </button>
              ) : canClick && s.href ? (
                <Link href={s.href} className="fs-btn">
                  {inner}
                </Link>
              ) : (
                <span className="fs-btn" aria-current={s.n === active ? "step" : undefined}>
                  {inner}
                </span>
              )}
            </li>
          );
        })}
      </ol>
      <Link href={chatHref} className="fs-chat">
        💬 ถามน้องรูม AI
      </Link>
      <style jsx global>{`
        .flow-stepper {
          max-width: 1120px;
          margin: 0 auto 14px;
          padding: 10px 14px;
          background: #fff;
          border: 1px solid #e6e8ef;
          border-radius: 16px;
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 10px;
          flex-wrap: wrap;
        }
        .fs-list {
          list-style: none;
          margin: 0;
          padding: 0;
          display: flex;
          align-items: center;
          gap: 6px;
          flex-wrap: wrap;
          flex: 1;
        }
        .fs-item {
          display: flex;
          align-items: center;
        }
        .fs-item:not(:last-child)::after {
          content: "›";
          color: #94a3b8;
          margin-left: 6px;
          font-weight: 700;
        }
        .flow-stepper .fs-btn {
          display: inline-flex;
          align-items: center;
          gap: 6px;
          padding: 5px 10px;
          border-radius: 999px;
          border: 1px solid transparent;
          background: transparent;
          font: inherit;
          font-size: 13px;
          font-weight: 600;
          color: #64748b;
          text-decoration: none;
        }
        .flow-stepper button.fs-btn,
        .flow-stepper a.fs-btn {
          cursor: pointer;
          text-decoration: none;
        }
        .flow-stepper button.fs-btn:hover,
        .flow-stepper a.fs-btn:hover {
          background: #f3ecff;
          color: #5a00d6;
        }
        .flow-stepper .fs-num {
          width: 22px;
          height: 22px;
          border-radius: 50%;
          display: inline-grid;
          place-items: center;
          font-size: 12px;
          font-weight: 800;
          background: #eef0f4;
          color: #64748b;
        }
        .flow-stepper .fs-item.now .fs-btn {
          background: #f3ecff;
          border-color: #d9ccff;
          color: #5a00d6;
          font-weight: 700;
        }
        .flow-stepper .fs-item.now .fs-num {
          background: #5a00d6;
          color: #fff;
        }
        .flow-stepper .fs-item.done .fs-btn {
          color: #0b1b3b;
        }
        .flow-stepper .fs-item.done .fs-num {
          background: #ddf5ec;
          color: #0f9d74;
        }
        .flow-stepper .fs-chat {
          border: 1.5px solid #d9ccff;
          background: #fff;
          color: #5a00d6;
          border-radius: 999px;
          padding: 6px 14px;
          font-size: 13px;
          font-weight: 700;
          text-decoration: none;
          white-space: nowrap;
          display: inline-flex;
          align-items: center;
        }
        .flow-stepper .fs-chat:hover {
          background: #f3ecff;
        }
        @media (max-width: 640px) {
          .flow-stepper {
            padding: 8px 10px;
          }
          .fs-btn {
            padding: 4px 7px;
            font-size: 12px;
          }
        }
      `}</style>
    </div>
  );
}
