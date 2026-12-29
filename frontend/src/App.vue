<script setup lang="ts">
import SearchBarHeader from './components/SearchBarHeader.vue';
import FilmItem from './components/FilmItem.vue';
import { useFilmStore, saveSearch } from './store';
import FilmDetailsModal from './components/FilmDetailsModal.vue';
import FilmChat from './components/FilmChat.vue';

const store = useFilmStore();

// Save on every store change: the search bar updates the films without a store action
store.$subscribe((_mutation, state) => saveSearch(state));
</script>

<template>
  <SearchBarHeader />
  <div class="section mt-0 pt-0" v-if="! store.showWishlist">
    <div class="columns">
      <div class="column is-full has-text-left">
        <h2 class="subtitle is-5" v-if="store.films.length > 0">
          {{ store.films.length }} films found for "{{ store.searchTerm }}"
        </h2>
      </div>
    </div>
    <div class="fixed-grid has-4-cols" v-if="store.films.length > 0">
      <div class="grid">
        <div class="cell" v-for="film in store.films" :key="film.imdbID">
          <FilmItem :film="film" />
        </div>
      </div>
    </div>
  </div>

<div class="section mt-0 pt-0" v-if="store.showWishlist">
    <div class="columns">
      <div class="column is-full has-text-left">
        <h2 class="subtitle is-5" v-if="store.wishlist.length > 0">
          Films in your  wishlist: {{ store.wishlist.length }}
        </h2>
      </div>
    </div>
    <div class="fixed-grid has-4-cols" v-if="store.wishlist.length > 0">
      <div class="grid">
        <div class="cell" v-for="film in store.wishlist" :key="film.imdbID">
          <FilmItem :film="film" />
        </div>
      </div>
    </div>
  </div>  
  <FilmDetailsModal />
  <FilmChat />
</template>

