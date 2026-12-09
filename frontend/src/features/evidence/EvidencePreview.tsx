import { useEffect, useState } from 'react';
import { Dialog } from '@/components/ui/Dialog';
import { Button } from '@/components/ui/Button';
import { env } from '@/lib/env';

function LocalImage({ file }: { file: File }) {
  const [src, setSrc] = useState('');
  useEffect(() => {
    const url = URL.createObjectURL(file);
    setSrc(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  return src ? <img src={src} alt="Local attachment preview" className="max-h-48 max-w-full rounded object-contain"/> : null;
}

export function EvidencePreview({ files, onClose, onUpload }: {
  files: File[]; onClose: () => void; onUpload: () => void;
}) {
  return <Dialog open={files.length > 0} onClose={onClose} title="Review before uploading"
    description="Mask passwords, codes, full account numbers and identity documents first. Keep the originals locally. Automated filtering can miss sensitive text."
    footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button onClick={onUpload}>Upload for review</Button></>}>
    <ul>{files.map((file, i) => <li key={i} className="mb-2 text-sm">
      <span>{file.name} · {Math.ceil(file.size / 1024)} KB</span>
      {['image/png', 'image/jpeg'].includes(file.type) && file.size <= env.maxUploadMb * 1024 * 1024 && <LocalImage file={file}/>}
    </li>)}</ul>
  </Dialog>;
}
