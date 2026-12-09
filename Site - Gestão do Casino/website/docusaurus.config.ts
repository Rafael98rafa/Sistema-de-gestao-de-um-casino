import {themes as prismThemes} from 'prism-react-renderer';
import type {Config} from '@docusaurus/types';
import type * as Preset from '@docusaurus/preset-classic';

const GITHUB_URL = 'https://github.com/Rafael98rafa/Sistema-de-gestao-de-um-casino';

const config: Config = {
  title: 'Casino Management System',
  tagline: 'Console application in Python to manage a casino',

  future: {
    v4: true,
  },

  // GitHub Pages
  url: 'https://rafael98rafa.github.io',
  baseUrl: '/Sistema-de-gestao-de-um-casino/',
  organizationName: 'Rafael98rafa',
  projectName: 'Sistema-de-gestao-de-um-casino',
  trailingSlash: false,

  onBrokenLinks: 'throw',

  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },

  presets: [
    [
      'classic',
      {
        docs: {
          sidebarPath: './sidebars.ts',
        },
        blog: false,
        theme: {
          customCss: './src/css/custom.css',
        },
      } satisfies Preset.Options,
    ],
  ],

  themeConfig: {
    colorMode: {
      respectPrefersColorScheme: true,
    },
    navbar: {
      title: 'Casino Management System',
      items: [
        {type: 'docSidebar', sidebarId: 'docsSidebar', position: 'left', label: 'Docs'},
        {href: GITHUB_URL, label: 'GitHub', position: 'right'},
      ],
    },
    footer: {
      copyright: `Casino Management System · ADC, ISE - Universidade do Algarve · ${new Date().getFullYear()}`,
    },
    prism: {
      theme: prismThemes.github,
      darkTheme: prismThemes.dracula,
    },
  } satisfies Preset.ThemeConfig,
};

export default config;
