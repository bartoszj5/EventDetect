import React, { useRef, useEffect, useState, useCallback } from 'react';

interface DetectedObject {
  class_name: string;
  confidence: number;
  bbox: [number, number, number, number];
}

interface DetectionImageComponentProps {
  src: string;
  alt: string;
  detectedObjects?: DetectedObject[];
  ignoredClasses?: string[];
  showBoundingBoxes?: boolean;
  className?: string;
  style?: React.CSSProperties;
  onClick?: (e: React.MouseEvent) => void;
}

const DetectionImageComponent: React.FC<DetectionImageComponentProps> = ({
  src,
  alt,
  detectedObjects = [],
  ignoredClasses = [],
  showBoundingBoxes = true,
  className = "",
  style = {},
  onClick
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const imageRef = useRef<HTMLImageElement>(null);
  const [imageLoaded, setImageLoaded] = useState(false);

  const drawDetections = useCallback(() => {
    const canvas = canvasRef.current;
    const image = imageRef.current;

    if (!canvas || !image || !imageLoaded || !showBoundingBoxes || detectedObjects.length === 0) {
      return;
    }

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    canvas.width = image.naturalWidth;
    canvas.height = image.naturalHeight;

    ctx.clearRect(0, 0, canvas.width, canvas.height);



    detectedObjects.forEach((obj) => {
      const [x1, y1, x2, y2] = obj.bbox;
      const isIgnored = ignoredClasses.some(
        ignoredClass => ignoredClass.toLowerCase() === obj.class_name.toLowerCase()
      );

      const color = isIgnored ? '#808080' : '#00FF00';
      const textColor = isIgnored ? '#C8C8C8' : '#FFFFFF';

      ctx.strokeStyle = color;
      ctx.lineWidth = 3;
      ctx.fillStyle = color;

      ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);

      const label = `${obj.class_name}: ${(obj.confidence * 100).toFixed(1)}%`;

      ctx.font = '16px Arial';
      ctx.textBaseline = 'top';

      const textMetrics = ctx.measureText(label);
      const textWidth = textMetrics.width;
      const textHeight = 20;

      ctx.fillRect(x1, y1 - textHeight - 4, textWidth + 8, textHeight + 4);

      ctx.fillStyle = textColor;
      ctx.fillText(label, x1 + 4, y1 - textHeight);
    });
  }, [detectedObjects, ignoredClasses, imageLoaded, showBoundingBoxes]);

  const handleImageLoad = () => {
    setImageLoaded(true);
  };

  useEffect(() => {
    if (imageLoaded) {
      drawDetections();
    }
  }, [drawDetections, imageLoaded]);

  useEffect(() => {
    const handleResize = () => {
      if (imageLoaded) {
        setTimeout(drawDetections, 100);
      }
    };

    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, [drawDetections, imageLoaded]);

  return (
    <div className={`relative inline-block ${className}`} style={style} onClick={onClick}>
      <img
        ref={imageRef}
        src={src}
        alt={alt}
        onLoad={handleImageLoad}
        onError={() => setImageLoaded(false)}
        className="max-w-full h-auto"
        style={{ display: 'block' }}
      />

      {showBoundingBoxes && (
        <canvas
          ref={canvasRef}
          className="absolute top-0 left-0 pointer-events-none"
          style={{
            width: '100%',
            height: '100%',
            objectFit: 'contain'
          }}
        />
      )}


    </div>
  );
};

export default DetectionImageComponent;



