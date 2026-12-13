import { defineStore } from 'pinia';
import {
  agentAccept,
  agentApplyPlan,
  agentCancelPlan,
  agentChat,
  evaluationChat,
  agentFeedback,
  agentHealth,
  agentPreviewPlan,
  agentProposals,
  agentReject,
} from '../services/agent';
import { message } from '../services/api';

export const useAgent = defineStore('agent', {
  state: () => ({
    sessionId: null,
    boundSessionId: null,
    sessionEpoch: 0,
    messages: [],
    sessions: {},
    proposals: [],
    plans: [],
    health: null,
    loading: false,
    planLoading: false,
    mutating: false,
    error: '',
    serial: 0,
    lastPayload: null,
    requestId: '',
  }),
  actions: {
    async bind(sessionId, options = {}) {
      if (!sessionId) return;
      const blind = Boolean(options.blind);
      const changed = this.sessionId !== sessionId;
      if (changed) {
        this.sessionId = sessionId;
        this.sessionEpoch += 1;
        this.serial += 1;
        this.loading = false;
        this.planLoading = false;
        this.mutating = false;
        this.error = '';
        this.lastPayload = null;
        this.requestId = '';
        this.proposals = [];
        this.plans = [];
        this.messages = this.sessions[sessionId] || [];
      }
      const epoch = this.sessionEpoch;
      if (!this.health) {
        try {
          const healthData = await agentHealth();
          if (epoch === this.sessionEpoch) this.health = healthData;
        } catch {
          if (epoch === this.sessionEpoch) this.health = { status: 'unavailable' };
        }
      }
      if (epoch !== this.sessionEpoch || this.sessionId !== sessionId) return;
      if (blind || sessionId === 'evaluation') {
        this.boundSessionId = sessionId;
        this.proposals = [];
        this.plans = [];
        return;
      }
      if (this.boundSessionId !== sessionId) {
        this.boundSessionId = sessionId;
        try {
          const list = await agentProposals(sessionId);
          if (epoch !== this.sessionEpoch || this.sessionId !== sessionId) return;
          this.proposals = list;
        } catch {
          if (epoch !== this.sessionEpoch || this.sessionId !== sessionId) return;
          this.proposals = [];
        }
      }
    },
    async send({ sessionId, message: text, imageId, boxId }) {
      const body = (text || '').trim();
      if (!body || this.loading || !sessionId) return;
      if (this.sessionId !== sessionId) {
        this.sessionId = sessionId;
        this.sessionEpoch += 1;
        this.plans = [];
        this.proposals = [];
        this.lastPayload = null;
        this.requestId = '';
        this.messages = this.sessions[sessionId] || [];
      }
      this.serial += 1;
      const ticket = this.serial;
      const epoch = this.sessionEpoch;
      const capturedContext = sessionId === 'evaluation' ? { image_id: null, box_id: null } : { image_id: imageId || null, box_id: boxId || null };
      const historyRequestIds = this.messages
        .filter((item) => item.role === 'assistant' && item.request_id && ['ok', 'insufficient_evidence'].includes(item.status))
        .slice(-6)
        .map((item) => item.request_id);
      const payload = sessionId === 'evaluation' ? { message: body } : { session_id: sessionId, message: body };
      if (historyRequestIds.length) payload.history_request_ids = historyRequestIds;
      if (capturedContext.image_id) payload.image_id = capturedContext.image_id;
      if (capturedContext.box_id) payload.box_id = capturedContext.box_id;
      this.lastPayload = payload;
      this.loading = true;
      this.error = '';
      this.messages.push({
        role: 'user',
        text: body,
        context: capturedContext,
        at: new Date().toISOString(),
      });
      this.sessions[sessionId] = this.messages;
      try {
        const response = await (sessionId === 'evaluation' ? evaluationChat(payload) : agentChat(payload));
        if (epoch !== this.sessionEpoch || ticket !== this.serial || this.sessionId !== sessionId) return;
        this.requestId = response.request_id || '';
        this.messages.push({
          role: 'assistant',
          text: response.reply || '',
          context: capturedContext,
          status: response.status,
          mode: response.mode,
          tool: response.tool,
          result: response.result || null,
          traces: response.traces || [],
          warnings: response.warnings || [],
          proposals: response.proposals || [],
          request_id: response.request_id || '',
          at: new Date().toISOString(),
        });
        if (response.proposals?.length) {
          this.proposals = [
            ...response.proposals,
            ...this.proposals.filter((item) => !response.proposals.some((next) => next.id === item.id)),
          ];
        }
        this.sessions[sessionId] = this.messages;
      } catch (error) {
        if (epoch !== this.sessionEpoch || ticket !== this.serial || this.sessionId !== sessionId) return;
        this.error = message(error);
        this.messages.push({
          role: 'error',
          text: this.error,
          context: capturedContext,
          at: new Date().toISOString(),
        });
        this.sessions[sessionId] = this.messages;
      } finally {
        if (epoch === this.sessionEpoch && ticket === this.serial) this.loading = false;
      }
    },
    async retry() {
      if (!this.lastPayload || (this.lastPayload.session_id ?? 'evaluation') !== this.sessionId) return;
      await this.send({
        sessionId: this.lastPayload.session_id ?? 'evaluation',
        message: this.lastPayload.message,
        imageId: this.lastPayload.image_id,
        boxId: this.lastPayload.box_id,
      });
    },
    clear() {
      if (!this.sessionId) return;
      this.serial += 1;
      this.loading = false;
      this.messages = [];
      this.sessions[this.sessionId] = [];
      this.error = '';
    },
    _setProposalStatus(proposalId, status) {
      this.proposals = this.proposals.map((item) => (item.id === proposalId ? { ...item, status } : item));
      this.messages = this.messages.map((msg) => (
        msg.proposals?.length
          ? { ...msg, proposals: msg.proposals.map((p) => (p.id === proposalId ? { ...p, status } : p)) }
          : msg
      ));
      if (this.sessionId) this.sessions[this.sessionId] = this.messages;
    },
    async accept(proposalId, sessionId, durationMs) {
      if (!sessionId || this.mutating || (this.sessionId !== null && this.sessionId !== sessionId)) {
        return { stale: true };
      }
      const epoch = this.sessionEpoch;
      this.mutating = true;
      try {
        const data = await agentAccept(proposalId, sessionId, durationMs);
        if (epoch !== this.sessionEpoch || (this.sessionId !== null && this.sessionId !== sessionId)) {
          return { stale: true };
        }
        this._setProposalStatus(proposalId, 'ACCEPTED');
        return { ...data, stale: false };
      } finally {
        if (epoch === this.sessionEpoch) this.mutating = false;
      }
    },
    async reject(proposalId, sessionId) {
      if (!sessionId || this.mutating || (this.sessionId !== null && this.sessionId !== sessionId)) {
        return { stale: true };
      }
      const epoch = this.sessionEpoch;
      this.mutating = true;
      try {
        const data = await agentReject(proposalId, sessionId);
        if (epoch !== this.sessionEpoch || (this.sessionId !== null && this.sessionId !== sessionId)) {
          return { stale: true };
        }
        this._setProposalStatus(proposalId, 'REJECTED');
        return { ...data, stale: false };
      } finally {
        if (epoch === this.sessionEpoch) this.mutating = false;
      }
    },
    async previewPlan(sessionId, options = {}) {
      if (!sessionId || this.planLoading || (this.sessionId !== null && this.sessionId !== sessionId)) return null;
      const epoch = this.sessionEpoch;
      this.planLoading = true;
      try {
        const data = await agentPreviewPlan(sessionId, options);
        if (epoch !== this.sessionEpoch || (this.sessionId !== null && this.sessionId !== sessionId)) return null;
        if (data?.plan) {
          this.plans = [data.plan, ...this.plans.filter((item) => item.id !== data.plan.id)];
        }
        return data;
      } finally {
        if (epoch === this.sessionEpoch) this.planLoading = false;
      }
    },
    async applyPlan(planId, sessionId) {
      if (!sessionId || this.mutating || (this.sessionId !== null && this.sessionId !== sessionId)) {
        return { stale: true };
      }
      const epoch = this.sessionEpoch;
      this.mutating = true;
      try {
        const data = await agentApplyPlan(planId, sessionId);
        if (epoch !== this.sessionEpoch || (this.sessionId !== null && this.sessionId !== sessionId)) {
          return { stale: true };
        }
        this.plans = this.plans.map((item) => {
          if (item.id === planId) return { ...item, status: 'APPLIED' };
          if (item.status === 'APPLIED') return { ...item, status: 'SUPERSEDED' };
          return item;
        });
        return { ...data, stale: false };
      } finally {
        if (epoch === this.sessionEpoch) this.mutating = false;
      }
    },
    async cancelPlan(planId, sessionId) {
      if (!sessionId || this.mutating || (this.sessionId !== null && this.sessionId !== sessionId)) {
        return { stale: true };
      }
      const epoch = this.sessionEpoch;
      this.mutating = true;
      try {
        const data = await agentCancelPlan(planId, sessionId);
        if (epoch !== this.sessionEpoch || (this.sessionId !== null && this.sessionId !== sessionId)) {
          return { stale: true };
        }
        this.plans = this.plans.map((item) => (item.id === planId ? { ...item, status: 'CANCELLED' } : item));
        return { ...data, stale: false };
      } finally {
        if (epoch === this.sessionEpoch) this.mutating = false;
      }
    },
    async feedback(helpful, comment = '', requestId = '') {
      const targetRequestId = requestId || this.requestId;
      if (!targetRequestId || !this.sessionId) return null;
      return agentFeedback({ session_id: this.sessionId === 'evaluation' ? 0 : this.sessionId, request_id: targetRequestId, helpful, comment });
    },
  },
});
