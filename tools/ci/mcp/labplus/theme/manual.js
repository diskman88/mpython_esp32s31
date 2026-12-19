// SPDX-License-Identifier: Apache-2.0
document.addEventListener('DOMContentLoaded', () => {
  const groups = document.querySelectorAll('.wy-menu-vertical > .caption')
  groups.forEach((label, i) => {
    const list = label.nextElementSibling
    if (!list || list.tagName !== 'UL') return
    const button = document.createElement('button')
    button.type = 'button'
    button.textContent = label.textContent
    button.dataset.number = String(i + 1).padStart(2, '0')
    list.id = 'lab-group-' + i
    button.setAttribute('aria-controls', list.id)
    function expand(open) {
      list.hidden = !open
      button.setAttribute('aria-expanded', String(open))
    }
    expand(!!list.querySelector('li.current') || (i === 0 && !!document.querySelector('.lab-home')))
    button.onclick = () => expand(list.hidden)
    label.replaceChildren(button)
  })
  document.querySelectorAll('.highlight-python pre').forEach(pre => {
    if (pre.closest('.lab-signature')) return
    const bar = document.createElement('div')
    bar.className = 'lab-code'
    bar.textContent = 'Python'
    if (navigator.clipboard) {
      const copy = document.createElement('button')
      copy.textContent = '复制代码'
      copy.onclick = async () => {
        try {
          await navigator.clipboard.writeText(pre.textContent)
          copy.textContent = '已复制'
        } catch {
          copy.textContent = '请手动复制'
        }
        setTimeout(() => { copy.textContent = '复制代码' }, 1800)
      }
      bar.append(copy)
    }
    pre.parentElement.before(bar)
  })
})
