import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ChatComposer } from '@/features/chat/components/ChatComposer';
import { spokenSecret } from '@/features/chat/useDictation';

const track = { stop: vi.fn(), onended: null };
const stream = { getTracks: () => [track], getAudioTracks: () => [track] };
const permission = vi.fn(async () => stream);
const terminate = vi.fn();
const post = vi.fn();
let dispatch: (data: unknown) => void;
let capture: (samples: Float32Array) => void;
let flush: () => void;
class FakeWorker {
  postMessage = post;
  terminate = terminate;
  set onmessage(handler: (message: { data: unknown }) => void) {
    dispatch = data => handler({ data });
  }
}
class FakeContext {
  resume = async () => {};
  close = vi.fn();
  audioWorklet = { addModule: async () => {} };
  createMediaStreamSource = () => ({ connect: vi.fn() });
}
class FakeNode {
  connect = vi.fn();
  disconnect = vi.fn();
  port = {
    postMessage: () => flush(),
    set onmessage(handler: (event: { data: Float32Array }) => void) {
      capture = data => handler({ data });
    },
  };
}

function setup() {
  const send = vi.fn();
  const view = render(<ChatComposer suggestions={[]} onSend={send} />);
  const input = screen.getByRole('textbox');
  fireEvent.change(input, { target: { value: 'Earlier draft' } });
  fireEvent.click(screen.getByLabelText('Start voice typing'));
  return { send, input, ...view };
}
async function ready() {
  await act(async () => { dispatch({ type: 'ready' }); });
}
beforeEach(() => {
  vi.clearAllMocks();
  vi.stubGlobal('isSecureContext', true);
  vi.stubGlobal('Worker', FakeWorker);
  vi.stubGlobal('AudioContext', FakeContext);
  vi.stubGlobal('AudioWorkletNode', FakeNode);
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: permission } });
  flush = () => capture(new Float32Array(16000).fill(0.2));
});
afterEach(() => vi.unstubAllGlobals());

describe('private voice typing', () => {
  it('releases the microphone before transcription, appends a draft and waits for explicit Send', async () => {
    const { send, input } = setup();
    expect(permission).not.toHaveBeenCalled();
    await ready();
    expect(screen.getByLabelText('Send message')).toBeDisabled();
    fireEvent.keyDown(input, { key: 'Enter' });
    fireEvent.click(screen.getByLabelText('Stop voice typing'));
    expect(track.stop).toHaveBeenCalledOnce();
    expect(post.mock.calls.at(-1)?.[0].language).toBe('english');
    await act(async () => dispatch({ type: 'result', text: 'A lost card' }));
    expect(input).toHaveValue('Earlier draft A lost card');
    expect(send).not.toHaveBeenCalled();
    fireEvent.change(input, { target: { value: 'Edited text' } });
    fireEvent.click(screen.getByLabelText('Send message'));
    expect(send).toHaveBeenCalledWith('Edited text');
  });

  it('undoes only dictated words', async () => {
    const { input } = setup();
    await ready();
    fireEvent.click(screen.getByLabelText('Stop voice typing'));
    await act(async () => dispatch({ type: 'result', text: 'New words' }));
    fireEvent.click(screen.getByText('Undo dictation'));
    expect(input).toHaveValue('Earlier draft');
  });

  it('ignores late results after cancellation', async () => {
    const { input } = setup();
    await ready();
    fireEvent.click(screen.getByText('Cancel'));
    await act(async () => dispatch({ type: 'result', text: 'Late text' }));
    expect(input).toHaveValue('Earlier draft');
    expect(track.stop).toHaveBeenCalledOnce();
    expect(terminate).toHaveBeenCalledOnce();
  });

  it('stops late microphone access if the user switches chats', async () => {
    let resolve!: (value: typeof stream) => void;
    permission.mockImplementationOnce(() => new Promise(done => { resolve = done; }));
    const view = setup();
    await ready();
    view.unmount();
    resolve(stream);
    await waitFor(() => expect(track.stop).toHaveBeenCalledOnce());
  });

  it('retains the draft after a permission denial', async () => {
    permission.mockRejectedValueOnce(new DOMException('', 'NotAllowedError'));
    const { input } = setup();
    await ready();
    expect(screen.getByText(/access is blocked/i)).toBeInTheDocument();
    expect(input).toHaveValue('Earlier draft');
    expect(input).not.toHaveAttribute('readonly');
  });

  it('discards silence before inference', async () => {
    flush = () => capture(new Float32Array(16000));
    setup();
    await ready();
    fireEvent.click(screen.getByLabelText('Stop voice typing'));
    expect(screen.getByText(/no speech detected/i)).toBeInTheDocument();
    expect(post).toHaveBeenCalledTimes(1);
  });

  it.each(['my OTP is 123456', 'O.T.P. one two three four', 'பின் எண் ஒன்று இரண்டு மூன்று நான்கு'])(
    'discards private transcription %s', async text => {
      const { input } = setup();
      await ready();
      fireEvent.click(screen.getByLabelText('Stop voice typing'));
      await act(async () => dispatch({ type: 'result', text }));
      expect(input).toHaveValue('Earlier draft');
      expect(screen.getByText(/private details detected/i)).toBeInTheDocument();
    });

  it('keeps the keyboard usable without microphone support', () => {
    vi.stubGlobal('isSecureContext', false);
    const { input } = setup();
    expect(input).not.toHaveAttribute('readonly');
    expect(screen.getByText(/HTTPS or localhost/)).toBeInTheDocument();
    expect(permission).not.toHaveBeenCalled();
    expect(spokenSecret('I did not share my PIN')).toBe(false);
  });
});
