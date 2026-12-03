import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { POST } from '@/src/app/api/demo/chat/route';

const okBody = { candidates: [{ content: { parts: [{ text: 'Hello there' }] } }] };
const busyBody = { error: { code: 503, message: 'This model is currently experiencing high demand.' } };

let ipCounter = 0;
function chatRequest() {
    ipCounter += 1;
    return new Request('http://localhost/api/demo/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'x-forwarded-for': `10.0.0.${ipCounter}` },
        body: JSON.stringify({ question: 'hi', contextChunks: ['ctx'], botConfig: {}, messageCount: 0 }),
    });
}

describe('demo chat Gemini retry', () => {
    beforeEach(() => {
        vi.useFakeTimers();
        vi.stubEnv('GEMINI_API_KEY', 'test-key');
    });

    afterEach(() => {
        vi.useRealTimers();
        vi.unstubAllEnvs();
        vi.unstubAllGlobals();
    });

    it('retries a transient 503 and returns the eventual answer', async () => {
        const fetchMock = vi.fn()
            .mockResolvedValueOnce(Response.json(busyBody, { status: 503 }))
            .mockResolvedValueOnce(Response.json(busyBody, { status: 503 }))
            .mockResolvedValueOnce(Response.json(okBody, { status: 200 }));
        vi.stubGlobal('fetch', fetchMock);

        const pending = POST(chatRequest());
        await vi.runAllTimersAsync();
        const data = await (await pending).json();

        expect(fetchMock).toHaveBeenCalledTimes(3);
        expect(data.text).toBe('Hello there');
    });

    it('gives up after three retries and surfaces the error', async () => {
        const fetchMock = vi.fn().mockImplementation(async () => Response.json(busyBody, { status: 503 }));
        vi.stubGlobal('fetch', fetchMock);

        const pending = POST(chatRequest());
        await vi.runAllTimersAsync();
        const data = await (await pending).json();

        expect(fetchMock).toHaveBeenCalledTimes(4);
        expect(data.text).toContain('high demand');
    });

    it('does not retry a non-transient error', async () => {
        const fetchMock = vi.fn().mockImplementation(async () =>
            Response.json({ error: { code: 400, message: 'bad request' } }, { status: 400 }));
        vi.stubGlobal('fetch', fetchMock);

        const pending = POST(chatRequest());
        await vi.runAllTimersAsync();
        const data = await (await pending).json();

        expect(fetchMock).toHaveBeenCalledTimes(1);
        expect(data.text).toContain('bad request');
    });
});
