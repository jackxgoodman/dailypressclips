/* ── Public page: bucket expand/collapse ──────────────────────── */

document.querySelectorAll('.bucket-header').forEach(header => {
  header.addEventListener('click', () => toggleBucket(header));
});

function toggleBucket(header) {
  const isOpen = header.getAttribute('aria-expanded') === 'true';
  const body = document.getElementById(header.getAttribute('aria-controls'));

  if (isOpen) {
    body.style.maxHeight = body.scrollHeight + 'px';
    // Force reflow so transition fires
    body.getBoundingClientRect();
    body.style.maxHeight = '0';
    body.style.overflow = 'hidden';
    header.setAttribute('aria-expanded', 'false');
    body.addEventListener('transitionend', () => {
      body.classList.remove('is-open');
    }, { once: true });
  } else {
    body.classList.add('is-open');
    body.style.overflow = 'hidden';
    body.style.maxHeight = body.scrollHeight + 'px';
    header.setAttribute('aria-expanded', 'true');
    body.addEventListener('transitionend', () => {
      // Allow free height after open so content can grow
      body.style.maxHeight = 'none';
      body.style.overflow = 'visible';
    }, { once: true });
  }
}

// Expand the first bucket by default if any exist
const firstHeader = document.querySelector('.bucket-header');
if (firstHeader) {
  toggleBucket(firstHeader);
}
