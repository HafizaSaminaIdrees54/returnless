import { defineConfig } from 'vite';
export default defineConfig({build:{lib:{entry:'src/returnless-fit.ts',name:'ReturnLessFit',formats:['iife'],fileName:()=> 'returnless-widget.js'},outDir:'dist',emptyOutDir:true}});
