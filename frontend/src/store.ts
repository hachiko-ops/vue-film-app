import { defineStore } from "pinia";
import axios from "axios";
import type { Film, AppState, ChatMessage, ChatSender } from "./interfaces.ts";
import { API_URL, API_KEY, CHAT_API_URL } from "./interfaces";

// Last results and chat messages: they survive a page refresh and end when the tab is closed
type SavedSearch = Pick<AppState, "films" | "searchTerm" | "chatMessages">;
const SAVED_SEARCH_KEY = "saved_search";

export function saveSearch({ films, searchTerm, chatMessages }: SavedSearch): void {
  sessionStorage.setItem(
    SAVED_SEARCH_KEY,
    JSON.stringify({ films, searchTerm, chatMessages }),
  );
}

function loadSearch(): SavedSearch {
  const saved = JSON.parse(sessionStorage.getItem(SAVED_SEARCH_KEY) || "{}");

  return {
    films: saved.films ?? [],
    searchTerm: saved.searchTerm ?? "",
    // JSON stores dates as strings: convert them back
    chatMessages: (saved.chatMessages ?? []).map((message: ChatMessage) => ({
      ...message,
      timestamp: new Date(message.timestamp),
    })),
  };
}

export const useFilmStore = defineStore("filmStore", {
  state: () =>
    ({
      ...loadSearch(),
      selectedFilm: null as Film | null,
      isModalOpen: false,
      wishlist: JSON.parse(localStorage.getItem("wishlist") || "[]") as Film[],
      showWishlist: false,
      isChatOpen: false,
      isChatLoading: false,
    }) as AppState,

  actions: {
    openModal(film: Film): void {
      this.isModalOpen = true;
      getFilmDetails(film);
    },
    closeModal(): void {
      this.isModalOpen = false;
      this.selectedFilm = null;
    },
    toggleWishlist(): void {
      this.showWishlist = !this.showWishlist;
    },
    toggleWishlistItem(film: Film): void {
      if (
        !this.wishlist.some(
          (wishlistFilm) => wishlistFilm.imdbID === film.imdbID,
        )
      ) {
        this.wishlist.push(film);
      } else {
        this.wishlist = this.wishlist.filter(
          (wishlistFilm) => wishlistFilm.imdbID !== film.imdbID,
        );
      }

      localStorage.setItem("wishlist", JSON.stringify(this.wishlist));
    },
    isInWishlist(film: Film): boolean {
      return this.wishlist.some(
        (wishlistFilm) => wishlistFilm.imdbID === film.imdbID,
      );
    },
    openChat(): void {
      this.isChatOpen = true;
    },
    closeChat(): void {
      this.isChatOpen = false;
    },
    addMessage(newMessage: string, sender: ChatSender): void {
      const message: ChatMessage = {
        id: this.chatMessages.length + 1,
        text: newMessage,
        sender: sender,
        timestamp: new Date(),
      };
      this.chatMessages.push(message);
    },
    async sendChatMessage(newMessage: string, session_id: string) {
      this.addMessage(newMessage, "user");
      this.isChatLoading = true;
      try {
        const response = await axios.get(
          `${CHAT_API_URL}search/${session_id}/`,
          { params: { s: newMessage } },
        );
        if (response.data.films.length == 0) {
          this.addMessage(response.data.suggest, "assistant");
          return;
        }
        this.films = [];
        this.films.push(...response.data.films);
        this.addMessage(
          "I've updated the film recommendations for you!",
          "assistant",
        );
        if (response.data.suggest) {
          this.addMessage(response.data.suggest, "assistant");
        }
      } catch (error) {
        console.error("Error sending chat message:", error);
        this.addMessage(
          "Something went wrong. Please try again in a moment.",
          "assistant",
        );
      } finally {
        this.isChatLoading = false;
      }
    },
  },
});

async function getFilmDetails(film: Film) {
  try {
    const response = await axios.get<Film>(API_URL, {
      params: {
        apikey: API_KEY,
        i: film.imdbID,
      },
    });
    const details = response.data;
    useFilmStore().selectedFilm = details;
  } catch (error) {
    console.error("Error fetching details movie:", error);
  }
}
