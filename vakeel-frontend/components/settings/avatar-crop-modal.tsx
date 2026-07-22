"use client";

import * as React from "react";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";

const OUTPUT_SIZE = 256;
const VIEWPORT_SIZE = 280;

export interface AvatarCropModalProps {
  file: File | null;
  onClose: () => void;
  onSave: (dataUrl: string) => void;
}

interface Offset {
  x: number;
  y: number;
}

export function AvatarCropModal({ file, onClose, onSave }: AvatarCropModalProps) {
  const [imageUrl, setImageUrl] = React.useState<string | null>(null);
  const [naturalSize, setNaturalSize] = React.useState({ width: 0, height: 0 });
  const [zoom, setZoom] = React.useState(1);
  const [offset, setOffset] = React.useState<Offset>({ x: 0, y: 0 });
  const dragState = React.useRef<{ startX: number; startY: number; originX: number; originY: number } | null>(
    null
  );
  const imgRef = React.useRef<HTMLImageElement>(null);

  React.useEffect(() => {
    if (!file) {
      setImageUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setImageUrl(url);
    setZoom(1);
    setOffset({ x: 0, y: 0 });
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function handleImageLoad(event: React.SyntheticEvent<HTMLImageElement>) {
    setNaturalSize({
      width: event.currentTarget.naturalWidth,
      height: event.currentTarget.naturalHeight,
    });
  }

  const baseScale =
    naturalSize.width && naturalSize.height
      ? Math.max(VIEWPORT_SIZE / naturalSize.width, VIEWPORT_SIZE / naturalSize.height)
      : 1;
  const scale = baseScale * zoom;

  function clampOffset(x: number, y: number, currentScale: number): Offset {
    const displayWidth = naturalSize.width * currentScale;
    const displayHeight = naturalSize.height * currentScale;
    const maxX = Math.max(0, (displayWidth - VIEWPORT_SIZE) / 2);
    const maxY = Math.max(0, (displayHeight - VIEWPORT_SIZE) / 2);
    return {
      x: Math.min(maxX, Math.max(-maxX, x)),
      y: Math.min(maxY, Math.max(-maxY, y)),
    };
  }

  function handlePointerDown(event: React.PointerEvent<HTMLDivElement>) {
    event.currentTarget.setPointerCapture(event.pointerId);
    dragState.current = { startX: event.clientX, startY: event.clientY, originX: offset.x, originY: offset.y };
  }

  function handlePointerMove(event: React.PointerEvent<HTMLDivElement>) {
    if (!dragState.current) return;
    const dx = event.clientX - dragState.current.startX;
    const dy = event.clientY - dragState.current.startY;
    setOffset(clampOffset(dragState.current.originX + dx, dragState.current.originY + dy, scale));
  }

  function handlePointerUp() {
    dragState.current = null;
  }

  function handleZoomChange(event: React.ChangeEvent<HTMLInputElement>) {
    const nextZoom = Number(event.target.value);
    setZoom(nextZoom);
    setOffset((prev) => clampOffset(prev.x, prev.y, baseScale * nextZoom));
  }

  function handleSave() {
    if (!imgRef.current || !naturalSize.width) return;
    const canvas = document.createElement("canvas");
    canvas.width = OUTPUT_SIZE;
    canvas.height = OUTPUT_SIZE;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const outputRatio = OUTPUT_SIZE / VIEWPORT_SIZE;
    const drawScale = scale * outputRatio;
    const displayWidth = naturalSize.width * drawScale;
    const displayHeight = naturalSize.height * drawScale;
    const dx = OUTPUT_SIZE / 2 - displayWidth / 2 + offset.x * outputRatio;
    const dy = OUTPUT_SIZE / 2 - displayHeight / 2 + offset.y * outputRatio;

    ctx.drawImage(imgRef.current, dx, dy, displayWidth, displayHeight);
    onSave(canvas.toDataURL("image/png"));
  }

  return (
    <Dialog open={Boolean(file)} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-sm">
        <DialogHeader>
          <DialogTitle>Crop your photo</DialogTitle>
        </DialogHeader>

        <div
          className="relative mx-auto touch-none overflow-hidden rounded-full border border-border bg-background"
          style={{ width: VIEWPORT_SIZE, height: VIEWPORT_SIZE }}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
        >
          {imageUrl && (
            // eslint-disable-next-line @next/next/no-img-element -- canvas cropping needs a raw HTMLImageElement, not next/image
            <img
              ref={imgRef}
              src={imageUrl}
              alt="Crop preview"
              onLoad={handleImageLoad}
              draggable={false}
              className="absolute left-1/2 top-1/2 max-w-none select-none"
              style={{
                width: naturalSize.width * scale,
                height: naturalSize.height * scale,
                transform: `translate(-50%, -50%) translate(${offset.x}px, ${offset.y}px)`,
              }}
            />
          )}
        </div>

        <div className="flex items-center gap-3 px-1">
          <span className="text-xs text-muted-foreground">Zoom</span>
          <input
            type="range"
            min={1}
            max={3}
            step={0.05}
            value={zoom}
            onChange={handleZoomChange}
            className="h-1.5 flex-1 accent-primary"
            aria-label="Zoom"
          />
        </div>

        <DialogFooter>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={handleSave}>Save photo</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
