import React from "react";

interface ErrorBoundaryProps {
  children: React.ReactNode;
  onReset?: () => void;
}

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(err: unknown): ErrorBoundaryState {
    return {
      hasError: true,
      message: err instanceof Error ? err.message : String(err),
    };
  }

  override render() {
    if (!this.state.hasError) {
      return this.props.children;
    }

    return (
      <div className="mx-auto my-8 max-w-xl rounded-[28px] border border-amber-300 bg-white p-7 text-center shadow-sm">
        <div className="font-mono-tech text-xs font-bold uppercase text-[#FF4F1F]">
          [ RECOVERABLE VIEW STATE · CACHE REFRESH ]
        </div>
        <h2 className="mt-2 font-editorial text-3xl text-[#141413]">
          Refreshing Classroom Module
        </h2>
        <p className="mt-2 text-xs text-[#5C5952]">
          {this.state.message || "A cached resource needed updating."}
        </p>
        <div className="mt-5 flex justify-center gap-3">
          <button
            type="button"
            onClick={() => {
              this.setState({ hasError: false, message: "" });
              this.props.onReset?.();
            }}
            className="rounded-full bg-[#141413] px-5 py-2.5 text-xs font-semibold text-white hover:bg-[#FF4F1F]"
          >
            Retry View
          </button>
          <button
            type="button"
            onClick={() => {
              window.location.href = "/";
            }}
            className="rounded-full border border-black/15 bg-[#FAF8F4] px-5 py-2.5 text-xs font-semibold text-[#141413]"
          >
            Back to Classroom Brief
          </button>
        </div>
      </div>
    );
  }
}
