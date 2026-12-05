import { useRef, useState } from "react";
import { Upload } from "lucide-react";
import { formatBytes } from "../../utils/format";

export default function DropZone({ onFilesSelected, disabled, limits }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);

  function handleList(fileList) {
    const picked = Array.from(fileList || []);
    if (picked.length > 0) {
      onFilesSelected(picked);
    }
  }

  function onDrop(event) {
    event.preventDefault();
    setDragging(false);
    if (!disabled) {
      handleList(event.dataTransfer?.files);
    }
  }

  function onKeyDown(event) {
    if ((event.key === "Enter" || event.key === " ") && !disabled) {
      event.preventDefault();
      inputRef.current?.click();
    }
  }

  const maxFile = limits?.max_file_bytes ? formatBytes(limits.max_file_bytes) : "100 MB";
  const maxFiles = limits?.max_files || 20;

  return (
    <div
      className={`dropzone ${dragging ? "dragging" : ""}`}
      role="button"
      tabIndex={0}
      aria-label="Drop files here or press Enter to browse files"
      onClick={() => !disabled && inputRef.current?.click()}
      onKeyDown={onKeyDown}
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={onDrop}
    >
      <input
        ref={inputRef}
        type="file"
        multiple
        hidden
        data-testid="file-input"
        onChange={(e) => {
          handleList(e.target.files);
          e.target.value = "";
        }}
      />
      <Upload size={28} aria-hidden="true" />
      <div className="dropzone-title">Drop files here to convert locally</div>
      <p className="dropzone-sub">
        Up to {maxFiles} files per batch, {maxFile} per file. Originals stay untouched on your device.
      </p>
      <button
        type="button"
        className="btn btn-primary"
        disabled={disabled}
        onClick={(e) => {
          e.stopPropagation();
          inputRef.current?.click();
        }}
      >
        Browse files
      </button>
    </div>
  );
}
