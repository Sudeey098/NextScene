"""Streamlit UI for adding friends, managing requests, and viewing the best-matched movie."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Optional

import pandas as pd
import streamlit as st

try:
    from src.friends import (
        find_best_matched_movie_for_friends,
        get_friends,
        get_incoming_friend_requests,
        get_outgoing_friend_requests,
        remove_friend,
        respond_to_friend_request,
        send_friend_request,
    )
    from src.rating_ui import render_movie_rating_panel, render_stars_svg
except ImportError:
    from friends import (
        find_best_matched_movie_for_friends,
        get_friends,
        get_incoming_friend_requests,
        get_outgoing_friend_requests,
        remove_friend,
        respond_to_friend_request,
        send_friend_request,
    )
    from rating_ui import render_movie_rating_panel, render_stars_svg


def _render_best_match_card(
    current_user: dict,
    friend: dict,
    movies_df: pd.DataFrame,
    ratings_stats: Optional[pd.DataFrame],
    db_path: Optional[Path | str] = None,
) -> None:
    """Compute and display the best-matched movie for `current_user` and `friend`."""
    match_data = find_best_matched_movie_for_friends(
        user_id_a=current_user["id"],
        user_id_b=friend["id"],
        movies_df=movies_df,
        ratings_stats=ratings_stats,
        db_path=db_path,
        top_n=3,
    )

    movie_lookup = movies_df.set_index("movieId")["title"].to_dict()

    c_stat1, c_stat2, c_stat3 = st.columns(3)
    c_stat1.metric(
        f"🎬 {current_user['username']} (İzlenen)",
        f"{match_data['user_a_watched_count']} film",
    )
    c_stat2.metric(
        f"🎬 {friend['username']} (İzlenen)",
        f"{match_data['user_b_watched_count']} film",
    )
    c_stat3.metric(
        "🤝 Ortak İzlenen",
        f"{len(match_data['common_watched_ids'])} film",
    )

    if match_data["common_watched_ids"]:
        common_titles = [
            movie_lookup.get(mid, f"Film #{mid}")
            for mid in match_data["common_watched_ids"][:5]
        ]
        st.caption("Ortak izlediğiniz filmler: " + ", ".join(common_titles))

    if match_data["shared_top_genres"]:
        st.caption("Öne çıkan ortak türler: " + ", ".join(match_data["shared_top_genres"]))

    best = match_data["best_movie"]
    if best is None:
        st.info(match_data["message"])
        return

    if match_data["status"] == "missing_one_user_history":
        st.warning(match_data["message"])
    else:
        st.success(match_data["message"])

    with st.container(border=True):
        st.markdown("🏆 **İkiniz İçin En İyi Eşleşen Film**")
        st.markdown(f"### {html.escape(best['display_title'])}")
        st.caption(
            f"📅 Yapım Yılı: {best['year']}  |  🎭 Türler: {html.escape(best['genres'])}"
        )

        score = max(0.0, min(1.0, float(best["match_score"])))
        st.progress(score, text=f"Ortak Eşleşme Puanı: %{score * 100:.0f}")

        if match_data["status"] == "ok":
            u_col1, u_col2 = st.columns(2)
            u_col1.caption(
                f"👤 {current_user['username']} zevkiyle uyum: "
                f"**%{best['user_a_match'] * 100:.0f}**"
            )
            u_col2.caption(
                f"👤 {friend['username']} zevkiyle uyum: "
                f"**%{best['user_b_match'] * 100:.0f}**"
            )

        if best.get("avg_rating") is not None:
            stars_html = render_stars_svg(best["avg_rating"], size=18)
            st.markdown(
                f'<div style="margin:0.35rem 0;">{stars_html} '
                f'<span style="margin-left:8px;vertical-align:middle;">'
                f'Veri Seti Puanı: <strong>{best["avg_rating"]:.2f} / 5</strong> '
                f'({best["rating_count"]} oy)</span></div>',
                unsafe_allow_html=True,
            )

        if best.get("overview"):
            st.markdown(f"**📖 Konu Özeti:** {best['overview']}")
        if best.get("cast"):
            st.markdown(f"**👥 Oyuncu Kadrosu:** {', '.join(best['cast'])}")

        render_movie_rating_panel(
            user_id=current_user["id"],
            movie_id=best["movieId"],
            key_prefix=f"friend_best_{friend['id']}",
            db_path=db_path,
        )

    alternatives = match_data.get("alternatives") or []
    if alternatives:
        with st.expander("🎬 Diğer Yüksek Eşleşmeli Alternatifler"):
            for idx, alt in enumerate(alternatives, start=2):
                alt_score = max(0.0, min(1.0, float(alt["match_score"])))
                rating_part = (
                    f" | ⭐ {alt['avg_rating']:.2f}/5"
                    if alt.get("avg_rating") is not None
                    else ""
                )
                st.markdown(
                    f"**{idx}. {alt['display_title']}** ({alt['year']}) — "
                    f"{alt['genres']} | Uyum: **%{alt_score * 100:.0f}**{rating_part}"
                )


def render_friends_page(
    current_user: dict,
    movies_df: pd.DataFrame,
    ratings_stats: Optional[pd.DataFrame] = None,
    db_path: Optional[Path | str] = None,
) -> None:
    """Render the Friends management and dual-user best-matched movie screen."""
    st.subheader("👥 Arkadaşlar ve Ortak Film Eşleşmesi")
    st.write(
        "Kullanıcı adı girerek arkadaşlık isteği gönderin. İstek kabul edildiğinde, "
        "ikinizin izlediği filmlere göre sizin için en iyi eşleşen film otomatik olarak bulunur."
    )

    feedback = st.session_state.pop("friend_feedback", None)
    if feedback:
        level, msg = feedback
        if level == "success":
            st.success(msg)
        else:
            st.error(msg)

    col_add, col_req = st.columns(2)

    with col_add:
        st.markdown("### ➕ Arkadaş Ekle")
        with st.form("add_friend_form", clear_on_submit=True):
            target_username = st.text_input(
                "Arkadaşınızın kullanıcı adı:",
                placeholder="Kullanıcı adını girin...",
                key="friend_username_input",
            )
            send_clicked = st.form_submit_button(
                "🤝 Arkadaşlık İsteği Gönder",
                use_container_width=True,
            )

        if send_clicked:
            ok, msg = send_friend_request(
                current_user["id"],
                target_username,
                db_path=db_path,
            )
            if ok:
                st.session_state["friend_feedback"] = ("success", msg)
                st.rerun()
            else:
                st.error(msg)

        outgoing = get_outgoing_friend_requests(current_user["id"], db_path=db_path)
        if outgoing:
            st.markdown("#### 📤 Gönderilen Bekleyen İstekler")
            for req in outgoing:
                st.caption(f"⏳ **{req['receiver_username']}** — onay bekleniyor")

    with col_req:
        st.markdown("### 📩 Gelen Arkadaşlık İstekleri")
        incoming = get_incoming_friend_requests(current_user["id"], db_path=db_path)
        if not incoming:
            st.info("Bekleyen arkadaşlık isteğiniz bulunmuyor.")
        else:
            for req in incoming:
                with st.container(border=True):
                    st.markdown(f"👤 **{req['sender_username']}** size arkadaşlık isteği gönderdi.")
                    b_acc, b_rej = st.columns(2)
                    if b_acc.button(
                        "✅ Kabul Et",
                        key=f"accept_req_{req['request_id']}",
                        type="primary",
                        use_container_width=True,
                    ):
                        ok, msg = respond_to_friend_request(
                            req["request_id"],
                            current_user["id"],
                            accept=True,
                            db_path=db_path,
                        )
                        st.session_state["selected_friend_id"] = req["sender_id"]
                        st.session_state["friend_feedback"] = (
                            "success" if ok else "error",
                            msg,
                        )
                        st.rerun()

                    if b_rej.button(
                        "❌ Reddet",
                        key=f"reject_req_{req['request_id']}",
                        use_container_width=True,
                    ):
                        ok, msg = respond_to_friend_request(
                            req["request_id"],
                            current_user["id"],
                            accept=False,
                            db_path=db_path,
                        )
                        st.session_state["friend_feedback"] = (
                            "success" if ok else "error",
                            msg,
                        )
                        st.rerun()

    st.divider()
    st.markdown("### 🤝 Arkadaşlarım ve En İyi Eşleşen Film")

    friends = get_friends(current_user["id"], db_path=db_path)
    if not friends:
        st.info(
            "Henüz kabul edilmiş bir arkadaşınız yok. Yukarıdan kullanıcı adı girerek "
            "arkadaşlık isteği gönderebilir veya gelen istekleri kabul edebilirsiniz."
        )
        return

    friend_ids = [f["id"] for f in friends]
    friend_by_id = {f["id"]: f for f in friends}

    selected_id = st.session_state.get("selected_friend_id")
    if selected_id not in friend_by_id:
        selected_id = friend_ids[0]
        st.session_state["selected_friend_id"] = selected_id

    if len(friends) > 1:
        selected_id = st.selectbox(
            "Ortak film eşleşmesini görmek istediğiniz arkadaşınızı seçin:",
            options=friend_ids,
            index=friend_ids.index(selected_id),
            format_func=lambda fid: f"👤 {friend_by_id[fid]['username']}",
            key="friend_match_selector",
        )
        st.session_state["selected_friend_id"] = selected_id

    selected_friend = friend_by_id[selected_id]

    header_col, remove_col = st.columns([4, 1])
    header_col.markdown(
        f"#### 🎬 {current_user['username']} & {selected_friend['username']}"
    )
    if remove_col.button(
        "Arkadaşı Çıkar",
        key=f"remove_friend_{selected_friend['id']}",
        use_container_width=True,
    ):
        remove_friend(current_user["id"], selected_friend["id"], db_path=db_path)
        st.session_state.pop("selected_friend_id", None)
        st.session_state["friend_feedback"] = (
            "success",
            f"'{selected_friend['username']}' arkadaş listenizden çıkarıldı.",
        )
        st.rerun()

    _render_best_match_card(
        current_user=current_user,
        friend=selected_friend,
        movies_df=movies_df,
        ratings_stats=ratings_stats,
        db_path=db_path,
    )
