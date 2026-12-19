"""Streamlit UI components for authentication, watch status, and 5-star ratings."""

import html
import uuid
from pathlib import Path
from typing import Optional

import streamlit as st

try:
    from src.auth_and_ratings import (
        authenticate_user,
        get_movie_rating_stats,
        get_user_by_id,
        get_user_movie_interaction,
        register_user,
        set_movie_rating,
        set_watch_status,
    )
except ImportError:
    from auth_and_ratings import (
        authenticate_user,
        get_movie_rating_stats,
        get_user_by_id,
        get_user_movie_interaction,
        register_user,
        set_movie_rating,
        set_watch_status,
    )

_STAR_POINTS = (
    "12,2 15.09,8.26 22,9.27 17,14.14 "
    "18.18,21.02 12,17.77 5.82,21.02 7,14.14 2,9.27 8.91,8.26"
)


def render_stars_svg(rating: Optional[float], size: int = 20) -> str:
    """Return an inline HTML 5-star SVG image filled proportionally to `rating` (0-5)."""
    score = max(0.0, min(5.0, float(rating))) if rating is not None else 0.0
    uid = uuid.uuid4().hex[:8]
    stars = []
    for idx in range(5):
        fill_pct = max(0.0, min(1.0, score - idx)) * 100.0
        grad_id = f"star-fill-{uid}-{idx}"
        stars.append(
            f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" '
            f'style="display:inline-block;vertical-align:middle;margin-right:2px;">'
            f"<defs>"
            f'<linearGradient id="{grad_id}" x1="0%" y1="0%" x2="100%" y2="0%">'
            f'<stop offset="{fill_pct:.0f}%" stop-color="#FACC15"/>'
            f'<stop offset="{fill_pct:.0f}%" stop-color="rgba(148,163,184,0.28)"/>'
            f"</linearGradient>"
            f"</defs>"
            f'<polygon points="{_STAR_POINTS}" fill="url(#{grad_id})" '
            f'stroke="#FACC15" stroke-width="1.3"/>'
            f"</svg>"
        )
    return "".join(stars)


def render_auth_screen(db_path: Optional[Path | str] = None) -> Optional[dict]:
    """Render login/register screen when unauthenticated; return user dict when valid."""
    current = st.session_state.get("current_user")
    if current is not None:
        verified = get_user_by_id(current.get("id"), db_path=db_path)
        if verified is not None:
            st.session_state["current_user"] = verified
            return verified
        st.session_state.pop("current_user", None)

    _, center_col, _ = st.columns([1, 2, 1])
    with center_col:
        st.subheader("🔐 Kullanıcı Girişi")
        st.write("Film izleme durumu işaretlemek ve oy vermek için giriş yapın veya kayıt olun.")

        login_tab, register_tab = st.tabs(["Giriş Yap", "Kayıt Ol"])

        with login_tab:
            with st.form("login_form"):
                login_user = st.text_input("Kullanıcı Adı", key="login_username")
                login_pass = st.text_input("Şifre", type="password", key="login_password")
                submitted = st.form_submit_button("Giriş Yap", use_container_width=True)

            if submitted:
                user, message = authenticate_user(login_user, login_pass, db_path=db_path)
                if user is not None:
                    st.session_state["current_user"] = user
                    st.success(message)
                    st.rerun()
                else:
                    st.error(message)

        with register_tab:
            with st.form("register_form"):
                reg_user = st.text_input("Kullanıcı Adı", key="register_username")
                reg_pass = st.text_input("Şifre", type="password", key="register_password")
                reg_pass2 = st.text_input("Şifre (Tekrar)", type="password", key="register_password_confirm")
                reg_submitted = st.form_submit_button("Kayıt Ol", use_container_width=True)

            if reg_submitted:
                if reg_pass != reg_pass2:
                    st.error("Girilen şifreler eşleşmiyor.")
                else:
                    user, message = register_user(reg_user, reg_pass, db_path=db_path)
                    if user is not None:
                        st.session_state["current_user"] = user
                        st.success(message)
                        st.rerun()
                    else:
                        st.error(message)

    return None


def _handle_star_click(
    user_id: int,
    movie_id: int,
    star_value: int,
    db_path: Optional[Path | str] = None,
) -> None:
    try:
        set_movie_rating(user_id, movie_id, star_value, db_path=db_path)
    except ValueError as err:
        st.session_state["rating_error_msg"] = str(err)


def render_movie_rating_panel(
    user_id: int,
    movie_id: int,
    movie_title: Optional[str] = None,
    key_prefix: str = "default",
    db_path: Optional[Path | str] = None,
) -> dict:
    """Render average rating, 'Filmi izledin mi?' buttons, and 5-star rating widget."""
    user = get_user_by_id(user_id, db_path=db_path)
    if user is None:
        st.warning("Oy vermek için geçerli bir kullanıcı hesabıyla giriş yapmalısınız.")
        return {"watched": None, "rating": None, "avg_rating": None, "rating_count": 0}

    movie_id = int(movie_id)
    stats = get_movie_rating_stats(movie_id, db_path=db_path)
    interaction = get_user_movie_interaction(user["id"], movie_id, db_path=db_path)

    if st.session_state.get("rating_error_msg"):
        st.error(st.session_state.pop("rating_error_msg"))

    with st.container(border=True):
        if movie_title:
            st.markdown(f"**{movie_title}**")

        stars_html = render_stars_svg(stats["avg_rating"], size=20)
        if stats["rating_count"] > 0:
            avg_text = (
                f"Ortalama Puan: <strong>{stats['avg_rating']:.2f} / 5</strong> "
                f"({stats['rating_count']} oy)"
            )
        else:
            avg_text = "Ortalama Puan: <strong>Henüz puanlanmamış</strong>"

        st.markdown(
            f'<div style="margin-bottom:0.5rem;">{stars_html} '
            f'<span style="margin-left:8px;vertical-align:middle;">{avg_text}</span></div>',
            unsafe_allow_html=True,
        )

        st.markdown("**🎬 Filmi izledin mi?**")
        col_yes, col_no = st.columns(2)
        watched = interaction["watched"]

        clicked_yes = col_yes.button(
            "✅ İzledim",
            key=f"watch_yes_{key_prefix}_{user['id']}_{movie_id}",
            type="primary" if watched is True else "secondary",
            use_container_width=True,
        )
        clicked_no = col_no.button(
            "❌ İzlemedim",
            key=f"watch_no_{key_prefix}_{user['id']}_{movie_id}",
            type="primary" if watched is False else "secondary",
            use_container_width=True,
        )

        if clicked_yes:
            set_watch_status(user["id"], movie_id, True, db_path=db_path)
            st.rerun()

        if clicked_no:
            set_watch_status(user["id"], movie_id, False, db_path=db_path)
            st.rerun()

        if watched is True:
            current_rating = interaction["rating"]
            st.markdown("**⭐ 5 üzerinden oy verin (yıldızlara tıklayın):**")

            with st.container(horizontal=True, gap="small"):
                for star in range(1, 6):
                    filled = current_rating is not None and star <= current_rating
                    st.button(
                        "★" if filled else "☆",
                        key=f"star_btn_{key_prefix}_{user['id']}_{movie_id}_{star}",
                        help=f"{star} / 5 Yıldız",
                        type="tertiary",
                        on_click=_handle_star_click,
                        args=(user["id"], movie_id, star, db_path),
                    )

            if current_rating is not None:
                user_stars = render_stars_svg(current_rating, size=16)
                st.markdown(
                    f'<div>{user_stars} <span style="margin-left:6px;vertical-align:middle;">'
                    f"Sizin puanınız: <strong>{html.escape(str(current_rating))} / 5</strong>"
                    f"</span></div>",
                    unsafe_allow_html=True,
                )
            else:
                st.caption("Puan vermek için yukarıdaki yıldızlara tıklayın.")
        elif watched is False:
            st.info("Bu filmi 'İzlemedim' olarak işaretlediniz. Oy vermek için önce 'İzledim' seçin.")
        else:
            st.info("5 üzerinden oy verebilmek için önce 'İzledim' veya 'İzlemedim' olarak işaretleyin.")

    return {
        "watched": interaction["watched"],
        "rating": interaction["rating"],
        "avg_rating": stats["avg_rating"],
        "rating_count": stats["rating_count"],
    }
