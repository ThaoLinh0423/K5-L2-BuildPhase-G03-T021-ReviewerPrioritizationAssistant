import { afterEach, describe, expect, it } from 'vitest';
import { mount } from '@vue/test-utils';
import LunaBot from './LunaBot.vue';

const wrappers = [];

function mountLuna(props = {}) {
  const wrapper = mount(LunaBot, { props });
  wrappers.push(wrapper);
  return wrapper;
}

describe('LunaBot', () => {
  afterEach(() => {
    wrappers.splice(0).forEach((wrapper) => wrapper.unmount());
  });

  it.each([
    ['idle', 'open', 'open'],
    ['happy', 'happy', 'happy'],
    ['thinking', 'open', 'open'],
    ['sleep', 'sleep', 'sleep'],
  ])('renders the %s eyes and mouth', (mood, eyes, mouth) => {
    const wrapper = mountLuna({ mood });
    expect(wrapper.classes()).toContain(`mood-${mood}`);
    expect(wrapper.find(`.luna-eyes-${eyes}`).exists()).toBe(true);
    expect(wrapper.find(`.luna-mouth-${mouth}`).exists()).toBe(true);
    expect(wrapper.findAll('.luna-mood-face > g, .luna-mood-face > path')).toHaveLength(2);
    if (eyes === 'open') {
      expect(wrapper.findAll('.luna-eyes-open circle[stroke="#fff"]')).toHaveLength(2);
      expect(wrapper.find('.luna-mouth-open path').attributes('fill')).toBe('#05a6a5');
    } else {
      expect(wrapper.findAll(`.luna-eyes-${eyes} path`)).toHaveLength(2);
      expect(wrapper.find(`.luna-mouth-${mouth}`).attributes('d')).toBe(mood === 'happy' ? 'M978 577 Q1017 610 1056 577' : 'M997 582 H1037');
    }
    expect(wrapper.find('.luna-antenna-glow').exists()).toBe(mood === 'thinking');
  });

  it('defaults to a decorative idle full mascot', () => {
    const wrapper = mountLuna();
    expect(wrapper.attributes('aria-hidden')).toBe('true');
    expect(wrapper.attributes('focusable')).toBe('false');
    expect(wrapper.attributes('viewBox')).toBe('740 120 510 910');
    expect(wrapper.find('.luna-body').exists()).toBe(true);
    expect(wrapper.find('.luna-left-arm').exists()).toBe(true);
    expect(wrapper.find('.luna-right-arm').exists()).toBe(true);
    expect(wrapper.find('.luna-shadow').exists()).toBe(true);
    expect(wrapper.find('.luna-eyes-open').exists()).toBe(true);
    expect(wrapper.props('still')).toBe(false);
    expect(wrapper.classes()).not.toContain('still');
    expect(wrapper.props('performing')).toBe(false);
    expect(wrapper.classes()).not.toContain('performing');
    expect(wrapper.props('greeting')).toBe(false);
    expect(wrapper.classes()).not.toContain('greeting');
    expect(wrapper.find('.luna-wink').exists()).toBe(false);
  });

  it('greets with a raised waving arm and a curved wink on the viewer right without performance effects', async () => {
    const wrapper = mountLuna({ greeting: true });
    expect(wrapper.classes()).toContain('greeting');
    expect(wrapper.classes()).not.toContain('performing');
    expect(wrapper.find('.luna-left-arm').exists()).toBe(true);
    expect(wrapper.find('.luna-motion-arcs').exists()).toBe(true);
    expect(wrapper.findAll('.luna-eyes-open circle[stroke="#fff"]')).toHaveLength(2);
    const eyes = wrapper.findAll('.luna-eyes-open > g');
    expect(eyes).toHaveLength(2);
    expect(eyes[0].classes()).not.toContain('luna-eye-right');
    expect(eyes[1].classes()).toContain('luna-eye-right');
    expect(eyes[1].find('circle').attributes('cx')).toBe('1076');
    expect(wrapper.find('.luna-wink').attributes('d')).toBe('M1042 504 Q1076 466 1110 504');
    expect(wrapper.find('.luna-mouth-open').exists()).toBe(true);
    for (const selector of ['.luna-burst', '.luna-antenna-glow', '.luna-sparkles', '.luna-performance-face', '.luna-eyes-happy']) {
      expect(wrapper.find(selector).exists()).toBe(false);
    }
    await wrapper.setProps({ greeting: false });
    expect(wrapper.classes()).not.toContain('greeting');
    expect(wrapper.find('.luna-wink').exists()).toBe(false);
  });

  it.each([
    ['still', { still: true }],
    ['performing', { performing: true }],
    ['thinking', { mood: 'thinking' }],
    ['happy', { mood: 'happy' }],
    ['sleeping', { mood: 'sleep' }],
  ])('suppresses the greeting while %s', (state, props) => {
    const wrapper = mountLuna({ greeting: true, ...props });
    expect(wrapper.props('greeting')).toBe(true);
    expect(wrapper.classes()).not.toContain('greeting');
    expect(wrapper.find('.luna-wink').exists()).toBe(false);
    expect(wrapper.find('.luna-performance-face').exists()).toBe(Boolean(props.performing));
  });

  it.each(['idle', 'thinking', 'happy'])('starts performing in %s without interaction', async (mood) => {
    const wrapper = mountLuna({ performing: true, mood });
    expect(wrapper.classes()).toContain('performing');
    await wrapper.setProps({ performing: false });
    expect(wrapper.classes()).not.toContain('performing');
  });

  it.each([
    ['still', { still: true }],
    ['sleeping', { mood: 'sleep' }],
  ])('suppresses the performance while %s', (state, props) => {
    const wrapper = mountLuna({ performing: true, ...props });
    expect(wrapper.props('performing')).toBe(true);
    expect(wrapper.classes()).not.toContain('performing');
    expect(wrapper.find('.luna-burst').exists()).toBe(false);
    expect(wrapper.find('.luna-sparkles').exists()).toBe(false);
    expect(wrapper.find('.luna-performance-face').exists()).toBe(false);
  });

  it('preserves still mood shapes and resumes performing when enabled', async () => {
    const wrapper = mountLuna({ still: true, performing: true });
    expect(wrapper.classes()).toContain('still');
    expect(wrapper.classes()).not.toContain('performing');
    expect(wrapper.find('.luna-eyes-open').exists()).toBe(true);
    await wrapper.setProps({ mood: 'thinking' });
    expect(wrapper.classes()).toContain('still');
    expect(wrapper.classes()).not.toContain('performing');
    expect(wrapper.find('.luna-antenna-glow').exists()).toBe(true);
    expect(wrapper.find('.luna-mouth-open').exists()).toBe(true);
    await wrapper.setProps({ still: false, mood: 'idle' });
    expect(wrapper.classes()).not.toContain('still');
    expect(wrapper.classes()).toContain('performing');
    expect(wrapper.find('.luna-burst').exists()).toBe(true);
  });

  it('omits the body, arms and ground shadow in the head variant', () => {
    const wrapper = mountLuna({ variant: 'head' });
    expect(wrapper.attributes('viewBox')).toBe('775 170 475 500');
    expect(wrapper.find('.luna-head').exists()).toBe(true);
    expect(wrapper.find('.luna-body').exists()).toBe(false);
    expect(wrapper.find('.luna-left-arm').exists()).toBe(false);
    expect(wrapper.find('.luna-right-arm').exists()).toBe(false);
    expect(wrapper.find('.luna-shadow').exists()).toBe(false);
  });

  it('uses distinct gradient ids and local references for two instances', () => {
    const wrapper = mount({ components: { LunaBot }, template: '<div><LunaBot /><LunaBot /></div>' });
    wrappers.push(wrapper);
    const bots = wrapper.findAllComponents(LunaBot);
    const ids = bots.map((bot) => bot.findAll('defs [id]').map((node) => node.attributes('id')));
    expect(ids[0]).toHaveLength(5);
    expect(ids[1]).toHaveLength(5);
    expect(new Set(ids.flat()).size).toBe(10);
    bots.forEach((bot, index) => {
      bot.findAll('[fill^="url(#"]').forEach((node) => {
        expect(ids[index]).toContain(node.attributes('fill').slice(5, -1));
      });
    });
  });

  it.each(['idle', 'happy', 'thinking', 'sleep'])('renders burst and sparkles only when performing in idle (%s)', async (mood) => {
    const wrapper = mountLuna({ mood });
    expect(wrapper.find('.luna-burst').exists()).toBe(false);
    expect(wrapper.find('.luna-sparkles').exists()).toBe(false);
    expect(wrapper.find('.luna-performance-face').exists()).toBe(false);
    await wrapper.setProps({ performing: true });
    expect(wrapper.find('.luna-burst').exists()).toBe(mood === 'idle');
    expect(wrapper.find('.luna-sparkles').exists()).toBe(mood === 'idle');
    expect(wrapper.find('.luna-performance-face').exists()).toBe(mood === 'idle');
    expect(wrapper.findAll('.luna-droplet')).toHaveLength(mood === 'idle' ? 8 : 0);
    expect(wrapper.findAll('.luna-sparkle')).toHaveLength(mood === 'idle' ? 2 : 0);
  });
});
